"""Stage 3 acceptance: UI smoke, negative tests, and real local narrated render."""
import json
import asyncio
import tempfile
from io import BytesIO
import math
from pathlib import Path
import sys
import wave
from uuid import uuid4
from unittest.mock import patch

from PIL import Image, ImageDraw
from moviepy import VideoFileClip
import numpy as np
from streamlit.testing.v1 import AppTest
from chatgpt_stage3_job import BASE, ROOT, parse_job, run_job, history, brand_card, cli_args, VOICES
from chatgpt_stage3_sources import download_stock, draft_script

async def probe_voice(voice):
    import edge_tts
    with tempfile.TemporaryDirectory(prefix="mpt-voice-") as directory:
        target=Path(directory)/"voice.mp3"
        try:
            await asyncio.wait_for(edge_tts.Communicate("這是台灣中文語音測試。",voice).save(str(target)),timeout=35)
            if not target.is_file() or target.stat().st_size==0:
                raise RuntimeError("No audio")
            from moviepy import AudioFileClip
            with AudioFileClip(str(target)) as clip:
                samples=clip.to_soundarray(fps=8000)
                if not clip.duration or not samples.size or not np.isfinite(samples).all() or np.max(np.abs(samples))<.001:
                    raise RuntimeError("Invalid audio")
            return {"voice":voice,"status":"passed"}
        except Exception as exc:
            return {"voice":voice,"status":"failed","error":str(exc)}

def main():
    for bad in ({"script":"test","command":"whoami"},{"script":"test","voice":"yes"},{"script":"test","voice_rate":2},{"script":"test","bgm_volume":True},{"script":"test","subtitle_animation":"bad"}):
        try: parse_job(json.dumps(bad))
        except ValueError: continue
        raise AssertionError("Invalid request accepted")
    try: download_stock({"url":"http://127.0.0.1:8503"})
    except ValueError: pass
    else: raise AssertionError("Unsafe stock URL accepted")
    with patch("chatgpt_stage3_sources.ollama_models",return_value=[]):
        try: draft_script("test","missing",30)
        except ValueError: pass
        else: raise AssertionError("Unknown Ollama model accepted")
    from chatgpt_live_acceptance import combined_test
    with patch("chatgpt_live_acceptance.verify_ollama",return_value="本機測試"), patch("chatgpt_live_acceptance.verify_stock") as stock, patch("chatgpt_live_acceptance.run_job",return_value=Path("mock.mp4")) as render:
        _,reports=combined_test()
        assert [x["status"] for x in reports]==["skipped","skipped","used"]
        stock.assert_not_called()
        assert render.call_args.args[1][0][0]=="local-demo.png"
        stock.side_effect=RuntimeError("provider unavailable")
        _,reports=combined_test("", "test-key")
        assert [x["status"] for x in reports]==["skipped","failed","used"]
        stock.side_effect=None
        stock.return_value=(("stock.mp4",b"fixture"),{"provider":"Pixabay","status":"passed"})
        _,reports=combined_test("", "test-key")
        assert [x["status"] for x in reports]==["skipped","passed"]
        assert render.call_args.args[1][0][0]=="stock.mp4"
    print("PASS: optional provider routing (mocked; not live API acceptance)",flush=True)
    ui=AppTest.from_file(str(ROOT/"scripts"/"chatgpt_stage3_ui.py"),default_timeout=30).run()
    assert not ui.exception, str(ui.exception)
    print("PASS: task validation, source boundary checks, UI initial render",flush=True)
    q=parse_job(json.dumps(dict(script="建築防護，從專業設計開始。重視每一項細節，讓品質與安全同行。這是翔越本機影片工作室的功能示範。",
                               title="建築防護",brand="sy",brand_outro=True,voice=True,voice_type="female",voice_rate=1.0,
                               transition="fade-in",motion="zoom",clip_duration=4,subtitle_mode="sentence",subtitle_position="safe_bottom",
                               subtitle_animation="pop_spring",bgm_volume=.15),ensure_ascii=False))
    assert Image.open(BytesIO(brand_card(q)[1])).size==(1080,1920)
    assets=[]
    for idx in range(2):
        im=Image.new("RGB",(720,1280),["#18394B","#25363D"][idx])
        d=ImageDraw.Draw(im)
        for i in range(6):
            x=70+i*95
            d.rectangle((x,200,x+60,1000),fill=["#68A7BC","#CAD9DE"][idx])
        b=BytesIO();im.save(b,format="PNG");assets.append((f"scene{idx}.png",b.getvalue()))
    # Original low-volume test tone only; not a commercial music track.
    rate=24000
    t=np.arange(rate*18)/rate
    pcm=(np.sin(2*math.pi*523.25*t)*0.15*32767).astype("<i2")
    buf=BytesIO()
    with wave.open(buf,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(pcm.tobytes())
    outroot=BASE/"stage3-acceptance"/uuid4().hex
    result=run_job(q,assets,("test.wav",buf.getvalue()),output_root=outroot)
    with VideoFileClip(str(result)) as clip:
        assert (clip.w,clip.h)==(1080,1920) and clip.duration>0
        assert clip.get_frame(0).size and clip.get_frame(max(0,clip.duration-.2)).size
        expected=np.array(Image.open(BytesIO(brand_card(q,outro=True)[1])).convert("RGB"),dtype=np.int16)
        actual=clip.get_frame(max(0,clip.duration-.3)).astype(np.int16)
        assert np.mean(np.abs(expected-actual))<15, "Brand outro frame not found"
        assert clip.audio is not None
        samples=clip.audio.to_soundarray(fps=8000)
        assert np.isfinite(samples).all() and np.max(np.abs(samples))>=.001
        assert "-->" in (result.parent/"subtitle.srt").read_text(encoding="utf-8-sig")
        record,video=history(outroot)[0]
        assert video==result.resolve() and record["music"] and record["settings"]["brand"]=="sy" and record["settings"]["brand_outro"]
        print(json.dumps({"status":"passed","scope":"stage3 local render, history, UI initial render, validation","file":str(result),"seconds":clip.duration,"resolution":[clip.w,clip.h]},ensure_ascii=False),flush=True)
    try:
        import edge_tts
        catalog=asyncio.run(asyncio.wait_for(edge_tts.list_voices(),timeout=25))
        print("VOICE_CATALOG "+json.dumps([v.get("ShortName") for v in catalog if v.get("Locale")=="zh-TW" and v.get("Gender")=="Male"]),flush=True)
    except Exception as exc:
        print("VOICE_CATALOG unavailable: "+str(exc),flush=True)
    for voice in VOICES.values():
        report=asyncio.run(probe_voice(voice))
        print("VOICE_CHECK "+json.dumps(report,ensure_ascii=False),flush=True)
    print("Review transition, motion, subtitles, narration and music mix manually. Each VOICE_CHECK is independent; failed voices are not verified. Live Ollama and stock providers require separate tests.",flush=True)

if __name__=="__main__":
    main()
