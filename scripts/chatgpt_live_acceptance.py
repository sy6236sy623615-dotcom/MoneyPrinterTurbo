"""Live free-service acceptance; no credentials in logs or source control."""
import json
import tempfile
from pathlib import Path
from moviepy import VideoFileClip
from chatgpt_stage3_sources import LOCAL_MODEL, ollama_models, draft_script, stock_search, download_stock
from chatgpt_stage3_job import BASE, parse_job, run_job

def verify_ollama():
    if LOCAL_MODEL not in ollama_models():
        raise RuntimeError("Local Qwen model is missing")
    script=draft_script("建築安全與日常維護",LOCAL_MODEL,15)
    return script

def verify_stock(provider,key):
    rows=stock_search(provider,key,"architecture")
    for row in rows[:5]:
        try:
            name,data=download_stock(row)
            with tempfile.TemporaryDirectory(prefix="mpt-stock-") as d:
                p=Path(d)/"test.mp4";p.write_bytes(data)
                with VideoFileClip(str(p)) as clip:
                    if min(clip.w,clip.h)<480 or clip.duration<=0 or not clip.get_frame(0).size:
                        continue
            return (name,data),{"provider":provider,"status":"passed","id":row["id"],"page":row["page"],"credit":row["credit"]}
        except Exception:
            continue
    raise RuntimeError("No supported stock video could be downloaded and decoded")

def combined_test(pexels_key,pixabay_key):
    script=verify_ollama()
    assets=[];reports=[]
    for provider,key in (("Pexels",pexels_key),("Pixabay",pixabay_key)):
        asset,report=verify_stock(provider,key)
        assets.append(asset);reports.append(report)
    q=parse_job(json.dumps({"script":script,"title":"建築安全","voice":True,"brand":"sy","brand_outro":True,"transition":"fade-in","motion":"zoom"},ensure_ascii=False))
    video=run_job(q,assets,output_root=BASE/"live-acceptance")
    return video,reports

if __name__=="__main__":
    try:
        script=verify_ollama()
        print(json.dumps({"service":"Ollama","status":"passed","model":LOCAL_MODEL,"script":script},ensure_ascii=False),flush=True)
    except Exception:
        print("Ollama validation failed; check local service and model.",flush=True)
        raise SystemExit(1)
