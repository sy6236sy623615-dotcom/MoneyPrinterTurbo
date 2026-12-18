"""V4 live integration using strict local narration and matched public stock."""
import json
import tempfile
from pathlib import Path
from moviepy import VideoFileClip
from chatgpt_stage4_ai import draft_script, LOCAL_MODEL, match_stock, count
from chatgpt_stage4_job import BASE, parse_job, run_job
from chatgpt_stage3_sources import download_stock
from chatgpt_live_acceptance import local_demo_asset

def combined_test(pexels_key="",pixabay_key="",progress=None):
    script=draft_script("建築安全與日常維護",LOCAL_MODEL,15)
    assets=[]; reports=[]
    for provider,key in (("Pexels",pexels_key),("Pixabay",pixabay_key)):
        if not key.strip():
            reports.append({"provider":provider,"status":"skipped","reason":"No key"});continue
        try:
            rows=match_stock(provider,key,script)
            for row in rows[:5]:
                try:
                    asset=download_stock(row)
                    with tempfile.TemporaryDirectory(prefix="mpt-v4-stock-") as directory:
                        source=Path(directory)/"stock.mp4";source.write_bytes(asset[1])
                        with VideoFileClip(str(source)) as clip:
                            if min(clip.w,clip.h)<480 or clip.duration<=0 or not clip.get_frame(0).size:
                                raise ValueError("Invalid stock video")
                    assets.append(asset)
                    reports.append({"provider":provider,"status":"passed","id":row["id"],"page":row["page"],"credit":row["credit"],"query":row["matched_query"]})
                    break
                except Exception:
                    continue
            else: raise RuntimeError("No matching downloadable video")
        except Exception:
            reports.append({"provider":provider,"status":"failed","reason":"Search or download unsuccessful"})
    if not assets:
        assets.append(local_demo_asset())
        reports.append({"provider":"Local synthetic demo","status":"used","reason":"No external stock video downloaded"})
    q=parse_job(json.dumps(dict(script=script,title="建築安全",voice=True,brand="sy",brand_outro=True,transition="fade-in",product_motion="push_in"),ensure_ascii=False))
    video=run_job(q,assets,output_root=BASE/"stage4-live-acceptance",progress=progress)
    reports.insert(0,{"provider":"Ollama","status":"passed","characters":count(script),"target_seconds":15})
    (video.parent/"source-credits.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding="utf-8")
    return video,reports

def verify_match(provider,key,script):
    """Live keyword matching, download, decode, attribution; no credentials returned."""
    rows=match_stock(provider,key,script)
    for row in rows[:5]:
        try:
            asset=download_stock(row)
            with tempfile.TemporaryDirectory(prefix="mpt-match-") as directory:
                source=Path(directory)/"stock.mp4";source.write_bytes(asset[1])
                with VideoFileClip(str(source)) as clip:
                    if min(clip.w,clip.h)<480 or clip.duration<=0 or not clip.get_frame(0).size:
                        raise ValueError("Invalid stock video")
                    report={"provider":provider,"status":"passed","id":row["id"],"page":row["page"],"credit":row["credit"],"query":row["matched_query"],"tags":row.get("tags",""),"metadata_score":row.get("metadata_score"),"visual_relevance":"pending_manual_review","resolution":[clip.w,clip.h],"seconds":clip.duration}
            return report,asset[1]
        except Exception:
            continue
    raise RuntimeError("No keyword-matched video passed download and decode")
