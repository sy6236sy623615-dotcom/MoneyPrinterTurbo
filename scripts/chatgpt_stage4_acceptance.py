"""Stage 4 acceptance. Tests report separately, no false pass for unavailable services."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from io import BytesIO
from unittest.mock import patch

from PIL import Image, ImageDraw
from moviepy import VideoFileClip
import numpy as np
from streamlit.testing.v1 import AppTest
from chatgpt_stage4_job import ROOT, BASE, parse_job, animate_photo, brand_card, SIZES
from chatgpt_stage4_ai import draft_script, count, clean, LIMITS, queries_for, match_stock, LOCAL_MODEL
from chatgpt_stage4_voice import diagnose_male

def fixture(path):
    im=Image.new("RGB",(720,1280),"#20282F")
    d=ImageDraw.Draw(im)
    for i in range(8):
        x=35+i*85
        d.rectangle((x,130+i*45,x+45,1100-i*35),fill=("#65B9DC" if i%2 else "#B5BCC4"))
    im.save(path)

def main():
    for bad in ({"script":"test","command":"whoami"},{"script":"test","product_motion":"exec"},{"script":"test","brand_outro":"yes"}):
        try: parse_job(json.dumps(bad))
        except ValueError: continue
        raise AssertionError("Invalid job accepted")
    try: clean("好的，以下是稿件：\n**標題**")
    except ValueError: pass
    else: raise AssertionError("Invalid narration accepted")
    assert count("建築，安全。")==4
    assert queries_for("防火捲門產品")[:1]==["industrial roller shutter"]
    with patch("chatgpt_stage4_ai.stock_search",return_value=[{"id":"1","tags":"roller shutter, steel door"},{"id":"1","tags":"roller shutter"},{"id":"2","tags":"excavator, quarry"}]):
        assert len(match_stock("Pixabay","test","防火捲門"))==1
    print("PASS: input and stock matching regression (mocked; not live stock API)",flush=True)
    ui=AppTest.from_file(str(ROOT/"scripts"/"chatgpt_stage4_ui.py"),default_timeout=60).run()
    assert not ui.exception,str(ui.exception)
    print("PASS: Stage 4 initial UI render",flush=True)
    for style in ("technology","fire","flood"):
        q=parse_job(json.dumps({"script":"測試","brand":"sy","brand_style":style}))
        assert Image.open(BytesIO(brand_card(q)[1])).size==SIZES[q["aspect"]]
    print("PASS: three brand card templates",flush=True)
    with tempfile.TemporaryDirectory(prefix="mpt-stage4-") as d:
        d=Path(d);photo=d/"fixture.png";fixture(photo)
        for mode in ("push_in","pull_out","pan_left","pan_right"):
            q=parse_job(json.dumps({"script":"測試","product_motion":mode,"clip_duration":2}))
            motion=animate_photo(photo,q)
            with VideoFileClip(str(motion)) as clip:
                a=clip.get_frame(.1).astype(np.int16);b=clip.get_frame(1.8).astype(np.int16)
                assert np.mean(np.abs(a-b))>1 and (clip.w,clip.h)==(540,960),mode
            print("PASS: motion "+mode,flush=True)
        q=parse_job(json.dumps({"script":"建築防護，從專業設計開始。重視每一個細節，讓品質與安全同行。","title":"第四階段驗收示範","brand":"sy","brand_style":"fire","brand_outro":True,"product_motion":"push_in","voice":True,"voice_type":"female","transition":"fade-in","clip_duration":3},ensure_ascii=False))
        req=d/"request.json";req.write_text(json.dumps(q,ensure_ascii=False),encoding="utf-8")
        command=[sys.executable,"-X","utf8",str(ROOT/"scripts"/"chatgpt_stage4_cli.py"),"--request",str(req),"--material",str(photo)]
        denied=subprocess.run(command,capture_output=True)
        assert denied.returncode!=0
        events=[]
        with subprocess.Popen(command+["--approve"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf-8",errors="replace") as proc:
            for line in proc.stdout:
                print(line.rstrip(),flush=True)
                try: events.append(json.loads(line))
                except ValueError: pass
            assert proc.wait()==0
        assert any(x.get("phase_progress")==1 for x in events)
        result=Path(next(x["file"] for x in reversed(events) if x.get("status")=="passed"))
        with VideoFileClip(str(result)) as clip:
            assert (clip.w,clip.h)==(1080,1920) and clip.duration>2
            assert clip.audio is not None
            samples=clip.audio.to_soundarray(fps=8000)
            assert samples.size and np.isfinite(samples).all() and np.max(np.abs(samples))>.001
            assert "-->" in (result.parent/"subtitle.srt").read_text(encoding="utf-8-sig")
            expected=np.array(Image.open(BytesIO(brand_card(q,outro=True)[1])).convert("RGB"),dtype=np.int16)
            actual=clip.get_frame(clip.duration-.3).astype(np.int16)
            assert np.mean(np.abs(expected-actual))<15
        print("PASS: actual local CLI render, audio, subtitles, outro and progress",flush=True)
    for seconds in (15,30,60):
        try:
            script=draft_script("建築安全與日常維護",LOCAL_MODEL,seconds)
            assert LIMITS[seconds][0]<=count(script)<=LIMITS[seconds][1]
            print(json.dumps({"service":"Ollama","seconds":seconds,"status":"passed","characters":count(script),"script":script},ensure_ascii=False),flush=True)
        except Exception as exc:
            print(json.dumps({"service":"Ollama","seconds":seconds,"status":"failed","error":str(exc)},ensure_ascii=False),flush=True)
    print("VOICE_DIAGNOSTIC "+json.dumps(diagnose_male(),ensure_ascii=False),flush=True)
    print("PASS: Stage 4 local baseline. Ollama quality and male voice results are independent. Live stock matching requires your local API key; visual and audio review required.",flush=True)
if __name__=="__main__":
    main()
