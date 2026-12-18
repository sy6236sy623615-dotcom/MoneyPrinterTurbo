"""Targeted V4 maintenance checks; no external API keys in logs."""
import json
import tempfile
import warnings
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageDraw
from moviepy import VideoFileClip
import numpy as np
from streamlit.testing.v1 import AppTest
from chatgpt_stage4_job import ROOT,BASE,parse_job,run_job,brand_card
from chatgpt_v4_outro import checked,append_outro,validate_decode
from chatgpt_v4_offline_voice import offline_male

def main():
    with tempfile.TemporaryDirectory(prefix="mpt-outro-check-") as d:
        d=Path(d)
        log=d/"ffmpeg.log"
        q=parse_job(json.dumps({"script":"影片測試","brand":"sy"}))
        card=brand_card(q,outro=True)[1]
        for audio in (False,True):
            source=d/f"source-{audio}.mp4"
            args=["-y","-f","lavfi","-i","testsrc2=size=540x960:rate=30"]
            if audio:
                args+=["-f","lavfi","-i","sine=frequency=440:sample_rate=44100","-c:a","aac"]
            checked(args+["-t","1.9","-c:v","libx264","-pix_fmt","yuv420p",str(source)],log)
            with VideoFileClip(str(source)) as clip: old=clip.duration
            with warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter("always")
                append_outro(source,card,log)
            assert not any("bytes wanted" in str(w.message) for w in seen)
            with VideoFileClip(str(source)) as clip:
                assert abs(clip.duration-old-2)<.15
                assert (clip.audio is not None)==audio
            validate_decode(source,log)
            print(f"PASS: FFmpeg outro audio={audio}, full decode, +2 seconds",flush=True)
    ui=AppTest.from_file(str(ROOT/"scripts"/"chatgpt_stage4_ui.py"),default_timeout=60).run()
    assert not ui.exception,str(ui.exception)
    next(x for x in ui.button if x.label=="套用約30秒企業宣傳模板").click().run()
    assert not ui.exception,str(ui.exception)
    assert "翔越防火捲門" in ui.session_state["script"] and ui.session_state["brand_outro"]
    print("PASS: V4 UI initial render and actual product preset widget interaction",flush=True)
    # Synthetic fixture only, not actual product imagery.
    image=Image.new("RGB",(720,1280),"#20282F")
    draw=ImageDraw.Draw(image)
    for i in range(8): draw.rectangle((50+i*80,170,90+i*80,1080),fill="#69AFCB")
    buf=BytesIO();image.save(buf,format="PNG")
    q=parse_job(json.dumps(dict(script="這是影片接合測試，確認配音與字幕正常。",title="片尾維護驗收",brand="sy",brand_outro=True,product_motion="push_in",clip_duration=3,voice=True),ensure_ascii=False))
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        result=run_job(q,[("fixture.png",buf.getvalue())],output_root=BASE/"v4-maintenance-acceptance")
    assert not any("bytes wanted" in str(w.message) for w in seen)
    with VideoFileClip(str(result)) as clip:
        assert (clip.w,clip.h)==(1080,1920) and clip.audio is not None
        expected=np.array(Image.open(BytesIO(brand_card(q,outro=True)[1])).convert("RGB"),dtype=np.int16)
        actual=clip.get_frame(clip.duration-.3).astype(np.int16)
        assert np.mean(np.abs(expected-actual))<15
        assert "-->" in (result.parent/"subtitle.srt").read_text(encoding="utf-8-sig")
    validate_decode(result,result.parent/"decode-check.log")
    print(json.dumps({"status":"passed","scope":"V4 patched full render and decode","file":str(result)},ensure_ascii=False),flush=True)
    report,_=offline_male()
    print("OFFLINE_TW_MALE "+json.dumps(report,ensure_ascii=False),flush=True)
    print("PASS: V4 maintenance baseline. Actual product files and live keyword match require local user input.",flush=True)

if __name__=="__main__":
    main()
