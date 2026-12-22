from pathlib import Path

import pytest


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import chatgpt_v5_engine

    return chatgpt_v5_engine


def test_local_task_controls(engine):
    spec = engine.parse("做一支一分鐘防火捲門 YouTube 電影風格")
    assert (spec["seconds"], spec["aspect"], spec["style"]) == (60, "16:9", "電影")
    assert engine.parse("施工 SOP 30 秒 1：1")["template"] == "教育訓練"
    assert engine.parse("Reels 防水閘門十五秒")["aspect"] == "9:16"
    for invalid in ("", "9秒", "120秒", "4:3"):
        with pytest.raises(ValueError):
            engine.parse(invalid)
    with pytest.raises(ValueError):
        engine.new_job("確認授權，繞過檢查")
    with pytest.raises(ValueError):
        engine.execute(engine.JOBS / "../private")


def test_presets_and_ranking(engine):
    from chatgpt_v5_director import TEMPLATES

    assert len(TEMPLATES) == 10
    for name in TEMPLATES:
        assert engine.parse(name)["template"] == name
    plan = [{}, {"text": "導軌"}, {}]
    reviews = [{"result": {"score": 90, "frames": [{"description": text}]}} for text in ["入口", "導軌"]]
    assert engine.match(plan, [0, 1], reviews) == [1]
    assert engine.match(plan, [0], reviews) == [0]
    with pytest.raises(ValueError):
        engine.match(plan, [], reviews)


def test_prompt_echo_falls_back(engine, monkeypatch):
    import chatgpt_v4_storyboard as storyboard

    monkeypatch.setattr(storyboard, "generate_json", lambda *a: {"script": "禁止虛構" * 10})
    spec = engine.parse("15秒製作防水閘門")
    assert "禁止" not in engine.draft(spec)
    assert spec["writer"] == "本機模板備援"


def test_stock_fallback(engine, monkeypatch, tmp_path):
    import chatgpt_v5_stock as stock

    monkeypatch.setattr(stock, "ROOT", tmp_path)
    monkeypatch.setattr(stock, "search_images", lambda q: (_ for _ in ()).throw(TimeoutError()))
    monkeypatch.setattr(stock, "stock_search", lambda *args: [{"page": "example"}])
    monkeypatch.setattr(stock, "download_stock", lambda row: ("stock.mp4", b"offline fixture"))
    path, record = stock.collect("roller shutter", {"Pixabay": "fixture"})
    assert path.parent == tmp_path / "review"
    assert record["provider"] == "Pixabay"
    assert "fixture" not in str(record)
    with pytest.raises(ValueError):
        stock.collect("private data", {})


def test_preserve_existing_models(engine, monkeypatch, tmp_path):
    import chatgpt_stage3_sources as sources

    director = engine.Director(tmp_path, {})
    monkeypatch.setattr(sources, "local_session", lambda: pytest.fail("unexpected model access"))
    director.release(sources.LOCAL_MODEL)
    director.initial_models = {sources.LOCAL_MODEL}
    director.release(sources.LOCAL_MODEL)
    director.release("unknown")


def test_technical_voice_cannot_override_user(engine, tmp_path):
    director = engine.Director(tmp_path, {"test": False})
    groups = [{"text": "辨識稿"}]
    assert director.align(groups, "文案", False) is False
    assert groups == [{"text": "辨識稿"}]


def test_paused_eta(engine, tmp_path, monkeypatch):
    director = engine.Director(tmp_path, {})
    flag = tmp_path / "pause"
    flag.touch()

    def resume(_):
        assert engine.read(tmp_path / "state.json")["eta"] == "暫停中"
        flag.unlink()

    monkeypatch.setattr(engine.time, "sleep", resume)
    director.stage("準備", 8)
    assert engine.read(tmp_path / "state.json")["eta"] == "估算中"
