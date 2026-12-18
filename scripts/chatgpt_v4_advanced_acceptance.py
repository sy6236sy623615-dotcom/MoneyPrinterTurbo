"""Targeted V4 advanced regression and actual FFmpeg encode/mux checks."""
import json
import tempfile
import subprocess
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from moviepy import VideoFileClip
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe
from streamlit.testing.v1 import AppTest
from chatgpt_stage4_job import ROOT,parse_job,brand_card
from chatgpt_v4_intro import animate_intro
from chatgpt_v4_subtitles import srt_text,mux_subtitles
from chatgpt_v4_storyboard import storyboard
from chatgpt_v4_voice_profile import create_profile
from chatgpt_v4_commons import search_images

def main():
    script="翔越防火捲門，重視產品工藝。專業設計，安全守護。"
    scenes=storyboard(script,30,use_ai=False)
    assert "".join(x["text"] for x in scenes)==script and scenes[-1]["end"]==30
    assert scenes[0]["intent"]=="product"
    with patch("chatgpt_v4_storyboard.generate_json",return_value={"scenes":[{"scene":1,"intent":"architecture"},{"scene":2,"intent":"closing"}]}):
        assert storyboard(script,30)[0]["intent"]=="product"
    print("PASS: storyboard logic and mock AI classification; live Ollama separate",flush=True)
    try: create_profile(Path("."),"test",("ref.wav",b"fake"),"test",consent=False)
    except ValueError: pass
    else: raise AssertionError("Consent missing")
    print("PASS: voice consent boundary; no model training or inference tested",flush=True)
    fixture={"query":{"pages":[{"title":"File:Door.jpg","imageinfo":[{"mime":"image/jpeg","width":1800,"height":1200,"thumburl":"https://upload.wikimedia.org/example.jpg","descriptionurl":"https://commons.wikimedia.org/wiki/File:Door.jpg","extmetadata":{"LicenseShortName":{"value":"CC BY 4.0"},"Artist":{"value":"Example author"}}}]}]}}
    with patch("chatgpt_v4_commons.requests.get") as get:
        res=get.return_value.__enter__.return_value
        res.status_code=200;res.json.return_value=fixture
        rows=search_images("roller shutter")
        assert len(rows)==1 and rows[0]["license"]=="CC BY 4.0"
        fixture["query"]["pages"][0]["imageinfo"][0]["extmetadata"]["LicenseShortName"]["value"]="Unknown"
        assert not search_images("roller shutter")
    print("PASS: Commons license metadata fixture; real API and download separate",flush=True)
    ui=AppTest.from_file(str(ROOT/"scripts"/"chatgpt_stage4_ui.py"),default_timeout=60).run()
    assert not ui.exception,str(ui.exception)
    print("PASS: V4 advanced UI initial render",flush=True)
    with tempfile.TemporaryDirectory(prefix="mpt-advanced-") as d:
        p=Path(d);q=parse_job(json.dumps(dict(script="測試",brand="sy",brand_visual="animated"),ensure_ascii=False))
        card=p/"intro.png";card.write_bytes(brand_card(q)[1])
        video=animate_intro(card,q)
        with VideoFileClip(str(video)) as clip:
            assert (clip.w,clip.h)==(1080,1920) and abs(clip.duration-2)<.1
            assert np.any(clip.get_frame(.45)!=clip.get_frame(1.35))
        print("PASS: actual animated brand asset, duration and frame changes",flush=True)
        subtitle=p/"narration.srt"
        subtitle.write_text(srt_text([{"start":.1,"end":1.8,"text":"字幕測試"}],2),encoding="utf-8")
        out=mux_subtitles(video,subtitle,p/"captioned.mp4")
        ff=get_ffmpeg_exe()
        def stream_hash(path):
            return subprocess.check_output([ff,"-v","error","-i",str(path),"-map","0:v:0","-c","copy","-f","hash","-hash","sha256","-"])
        assert stream_hash(video)==stream_hash(out)
        recovered=subprocess.check_output([ff,"-v","error","-i",str(out),"-map","0:s:0","-f","srt","-"]).decode("utf-8")
        assert "字幕測試" in recovered
        print("PASS: soft subtitle mux with unchanged encoded video stream; ASR still separate",flush=True)
    print("PASS: advanced baseline; live Commons, Ollama vision, GPT-SoVITS and Whisper require local verification.",flush=True)
if __name__=="__main__": main()
