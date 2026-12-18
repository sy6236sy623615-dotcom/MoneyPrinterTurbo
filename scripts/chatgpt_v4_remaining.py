"""Remaining V4 checks; separate live stock and actual product verification."""
import argparse
import getpass
import json
import os
import re
from pathlib import Path
from datetime import datetime
from uuid import uuid4

from chatgpt_stage4_job import BASE,HISTORY,parse_job

def save_report(folder,name,report):
    folder.mkdir(parents=True,exist_ok=True)
    (folder/name).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")

def stock():
    from chatgpt_stage4_live import verify_match
    if not __import__("sys").stdin.isatty():
        raise RuntimeError("Run from an interactive local terminal")
    key=getpass.getpass("Pixabay API key (hidden; Enter to skip): ").strip()
    if not key:
        print("PIXABAY_MATCH skipped: no key",flush=True)
        return
    folder=BASE/"v4-remaining-acceptance"/uuid4().hex
    try:
        report,video=verify_match("Pixabay",key,"建築防護與日常維護，重視施工安全。")
        folder.mkdir(parents=True)
        preview=folder/"matched-stock.mp4"
        preview.write_bytes(video)
        report.update(visual_relevance="pending manual review",preview=str(preview))
        save_report(folder,"stock-report.json",report)
        print("PIXABAY_MATCH "+json.dumps(report,ensure_ascii=False),flush=True)
        if os.name=="nt": os.startfile(str(preview))
    except Exception:
        report={"provider":"Pixabay","status":"failed","reason":"Search, download or decode did not pass"}
        save_report(folder,"stock-report.json",report)
        print("PIXABAY_MATCH "+json.dumps(report),flush=True)

def product(video):
    from moviepy import VideoFileClip
    from chatgpt_stage4_job import SIZES
    from chatgpt_v4_outro import validate_decode
    import numpy as np
    video=Path(video).resolve()
    if not video.is_relative_to(HISTORY.resolve()) or video.name!="final-1.mp4" or not video.is_file():
        raise ValueError("Expected a V4 product output in local job history")
    job=video.parents[3]
    record=json.loads((job/"job.json").read_text(encoding="utf-8"))
    q=parse_job(json.dumps(record["settings"],ensure_ascii=False))
    if record.get("status")!="passed" or (job/record["video"]).resolve()!=video:
        raise ValueError("Job manifest does not match")
    validate_decode(video,job/"final-decode-check.log")
    with VideoFileClip(str(video)) as clip:
        if (clip.w,clip.h)!=SIZES[q["aspect"]] or clip.duration<=0:
            raise ValueError("Output resolution or duration invalid")
        if q["voice"]:
            if clip.audio is None: raise ValueError("Missing audio")
            samples=clip.audio.to_soundarray(fps=8000)
            if not samples.size or not np.isfinite(samples).all() or np.max(np.abs(samples))<.001:
                raise ValueError("Missing audible samples")
            if not re.search(r"\d\d:\d\d:\d\d,\d{3}\s+-->",(video.parent/"subtitle.srt").read_text(encoding="utf-8-sig")):
                raise ValueError("Missing SRT timing")
        report=dict(status="passed",scope="local CLI product render and complete decode",file=str(video),
                    duration=clip.duration,resolution=[clip.w,clip.h],audio=clip.audio is not None,
                    user_supplied_assets=True,product_identity_and_visual_quality="pending manual review",
                    checked_at=datetime.now().isoformat(timespec="seconds"))
    save_report(job,"product-acceptance.json",report)
    print("PRODUCT_RENDER "+json.dumps(report,ensure_ascii=False),flush=True)
    if os.name=="nt": os.startfile(str(video))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["stock","product"])
    p.add_argument("--video",type=Path)
    a=p.parse_args()
    if a.mode=="stock": stock()
    elif a.video: product(a.video)
    else: p.error("--video is required")
