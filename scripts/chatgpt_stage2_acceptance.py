"""Acceptance: strict task validation plus a narrated two-scene sample."""
import json
from io import BytesIO
from pathlib import Path
import sys
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont
from moviepy import VideoFileClip
import numpy as np

from chatgpt_local_job import BASE, ROOT, parse_request, run_job

def main():
    for invalid in ('{"command":"whoami"}', '{"script":"test","voice":"true"}', '{"script":"test","aspect":"4:3"}', '{"script":""}'):
        try:
            parse_request(invalid)
        except ValueError:
            continue
        raise AssertionError("Invalid task accepted")
    print("PASS: task schema rejects unexpected fields and invalid settings", flush=True)
    fontpath = ROOT / "resource" / "fonts" / "MicrosoftYaHeiBold.ttc"
    title = ImageFont.truetype(str(fontpath), 68)
    small = ImageFont.truetype(str(fontpath), 36)
    assets = []
    for idx, headline, detail in [(1,"建築防護","專業製作・安全守護"),(2,"品質與工藝","從設計到施工")]:
        im = Image.new("RGB", (720,1280), "#142733")
        draw = ImageDraw.Draw(im)
        draw.rectangle((55,150,665,980), outline="#70C8DA", width=4)
        draw.rectangle((90,200,630,215), fill="#70C8DA")
        draw.text((360,385),headline,anchor="mm",font=title,fill="white")
        draw.text((360,510),detail,anchor="mm",font=small,fill="#BDE2E9")
        draw.text((360,860),f"DEMO / 0{idx}",anchor="mm",font=small,fill="#70C8DA")
        buf = BytesIO()
        im.save(buf,format="PNG")
        assets.append((f"scene{idx}.png",buf.getvalue()))
    request = parse_request(json.dumps({"script":"建築防護，從專業設計開始。我們重視每一個細節，讓品質與安全同行。這是一段影片製作功能示範。","aspect":"9:16","voice":True},ensure_ascii=False))
    result = run_job(request,assets,output_root=BASE/"stage2-acceptance"/uuid4().hex)
    subtitle = result.parent / "subtitle.srt"
    with VideoFileClip(str(result)) as clip:
        assert (clip.w,clip.h)==(1080,1920) and clip.duration>0
        assert clip.get_frame(0).size and clip.get_frame(max(0,clip.duration-0.2)).size
        assert clip.audio is not None
        samples=clip.audio.to_soundarray(fps=8000)
        assert np.isfinite(samples).all() and np.max(np.abs(samples))>=0.001
        assert subtitle.is_file() and "-->" in subtitle.read_text(encoding="utf-8-sig")
        print(json.dumps({"status":"passed","scope":"stage2 local job: two synthetic slides + Edge TTS + SRT + MP4","file":str(result),"seconds":clip.duration,"width":clip.w,"height":clip.h},ensure_ascii=False),flush=True)
    print("Review picture, subtitle layout and narration manually.",flush=True)

if __name__ == "__main__":
    main()
