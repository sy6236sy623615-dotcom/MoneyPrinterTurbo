"""Targeted V4 upgrade acceptance. No API keys, model downloads, or repeated TTS probes."""
import json
import time
import tempfile
import wave
from pathlib import Path
from io import BytesIO
from unittest.mock import patch
from PIL import Image,ImageDraw
import numpy as np
from moviepy import VideoFileClip
from streamlit.testing.v1 import AppTest
from chatgpt_stage4_job import BASE,ROOT,parse_job,animate_photo,brand_card,run_job
from chatgpt_stage4_ai import match_stock,relevance,queries_for
from chatgpt_v4_perf import cached_motion,estimate_profile
from chatgpt_v4_outro import validate_decode
from chatgpt_v4_voice_readiness import readiness
from chatgpt_v4_audio import inspect_audio

def main():
    rows=[{"id":"1","tags":"excavator, quarry, construction"},{"id":"2","tags":"industrial roller shutter, steel door"},{"id":"3","tags":"architecture, factory"},{"id":"4","tags":"flood gate"}]
    with patch("chatgpt_stage4_ai.stock_search",return_value=rows):
        assert [x["id"] for x in match_stock("Pixabay","fixture","防火捲門")]==["2"]
        assert [x["id"] for x in match_stock("Pixabay","fixture","防水閘門")]==["4"]
        assert "1" not in [x["id"] for x in match_stock("Pixabay","fixture","建築防護")]
    with patch("chatgpt_stage4_ai.stock_search",return_value=rows[:1]):
        assert not match_stock("Pixabay","fixture","防火捲門")
    print("PASS: strict stock metadata rejection (fixtures, not live API or visual AI)",flush=True)
    q=parse_job(json.dumps(dict(script="建築防護，從專業設計開始。",title="維護升級測試",brand="sy",brand_outro=True,brand_visual="premium",product_motion="push_in",clip_duration=2,voice=True),ensure_ascii=False))
    im=Image.new("RGB",(720,1280),"#182D39")
    draw=ImageDraw.Draw(im)
    for i in range(8): draw.rectangle((35+i*80,180,80+i*80,1060),fill="#73B9D5")
    buf=BytesIO();im.save(buf,format="PNG")
    assert brand_card(q)[1]!=brand_card({**q,"brand_visual":"classic"})[1]
    with tempfile.TemporaryDirectory(prefix="mpt-v4-upgrade-") as d:
        d=Path(d)
        p=d/"photo.png";p.write_bytes(buf.getvalue())
        t=time.monotonic();a=cached_motion(p,q,animate_photo,d);cold=time.monotonic()-t
        before=a.read_bytes()
        t=time.monotonic()
        with patch("chatgpt_stage4_job.animate_photo",side_effect=AssertionError("Cache miss")):
            b=cached_motion(p,q,lambda *_: (_ for _ in ()).throw(AssertionError("Cache miss")),d)
        warm=time.monotonic()-t
        assert b.read_bytes()==before
        with VideoFileClip(str(b)) as clip:
            assert (clip.w,clip.h)==(540,960)
            assert np.mean(np.abs(clip.get_frame(.1).astype(np.int16)-clip.get_frame(1.8).astype(np.int16)))>1
        print("MOTION_CACHE "+json.dumps(dict(status="passed",cold_seconds=round(cold,3),warm_seconds=round(warm,3),scope="single image motion, not full video")),flush=True)
        for i,seconds in enumerate((40,50,60)):
            folder=d/str(i);folder.mkdir()
            (folder/"job.json").write_text(json.dumps(dict(status="passed",engine_revision="v4-perf-1",asset_count=2,recorded_narration=False,settings=q,wall_seconds=seconds)),encoding="utf-8")
        assert estimate_profile(d,q,2,False)==50
        assert estimate_profile(d,q,3,False) is None
        assert estimate_profile(d,q,2,True) is None
        print("PASS: ETA eligibility and median fixture; real accuracy pending comparable history",flush=True)
    ui=AppTest.from_file(str(ROOT/"scripts"/"chatgpt_stage4_ui.py"),default_timeout=60).run()
    assert not ui.exception,str(ui.exception)
    next(x for x in ui.button if x.label=="套用約30秒企業宣傳模板").click().run()
    assert not ui.exception,str(ui.exception)
    assert ui.session_state["brand_visual"]=="premium"
    print("PASS: upgraded UI and product preset interaction",flush=True)
    # Synthetic tone tests audio transport only, not a human voice or voice clone.
    t=np.arange(24000*4)/24000
    pcm=(np.sin(2*np.pi*440*t)*.2*32767).astype("<i2")
    wav=BytesIO()
    with wave.open(wav,"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(pcm.tobytes())
    with tempfile.TemporaryDirectory(prefix="mpt-audio-validation-") as directory:
        source=Path(directory)/"tone.wav"
        source.write_bytes(wav.getvalue())
        report=inspect_audio(source)
        assert abs(report["seconds"]-4)<.1 and report["peak"]>.05
        silent=Path(directory)/"silence.wav"
        with wave.open(str(silent),"wb") as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(bytes(24000*2))
        corrupt=Path(directory)/"corrupt.wav";corrupt.write_bytes(b"invalid audio")
        for invalid in (silent,corrupt):
            try: inspect_audio(invalid)
            except ValueError: pass
            else: raise AssertionError("Invalid audio accepted")
        try: inspect_audio(source,max_seconds=1)
        except ValueError: pass
        else: raise AssertionError("Overlong audio accepted")
        print("AUDIO_INPUT "+json.dumps(dict(status="passed",**report,silent_rejected=True,corrupt_rejected=True,overlong_rejected=True)),flush=True)
    result=run_job(q,[("fixture.png",buf.getvalue())],output_root=BASE/"v4-upgrade-acceptance",narration=("tone.wav",wav.getvalue()))
    validate_decode(result,result.parent/"decode-check.log")
    manifest=json.loads((result.parents[3]/"job.json").read_text(encoding="utf-8"))
    assert manifest["recorded_narration"] and manifest["status"]=="passed"
    with VideoFileClip(str(result)) as clip:
        assert clip.audio is not None and (clip.w,clip.h)==(1080,1920)
    output_info=inspect_audio(result,max_seconds=610)
    assert output_info["peak"]>.01 and output_info["seconds"]>=3.9
    render_log=(result.parents[3]/"render.log").read_text(encoding="utf-8",errors="replace")
    assert "using custom audio file" in render_log
    print("RECORDED_AUDIO "+json.dumps(dict(status="passed",scope="synthetic local audio transport; no voice cloning or subtitle alignment",output_audio=output_info,file=str(result)),ensure_ascii=False),flush=True)
    print("VOICE_READINESS "+json.dumps(readiness(BASE),ensure_ascii=False),flush=True)
    print("PASS: targeted V4 upgrade baseline; live stock, actual voice and real ETA accuracy remain separate.",flush=True)
if __name__=="__main__":
    main()
