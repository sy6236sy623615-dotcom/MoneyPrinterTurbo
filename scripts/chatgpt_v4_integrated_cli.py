"""Explicitly approved local enterprise job, suitable for a local terminal agent."""
import argparse,json
from pathlib import Path
from filelock import FileLock
from chatgpt_stage4_job import HISTORY,MAX_BYTES
from chatgpt_v4_integrated import run_integrated,TOPICS

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--request",type=Path,required=True)
    p.add_argument("--material",type=Path,action="append",required=True)
    voice=p.add_mutually_exclusive_group(required=True)
    voice.add_argument("--narration",type=Path)
    voice.add_argument("--profile")
    p.add_argument("--approve",action="store_true")
    p.add_argument("--benchmark",action="store_true")
    p.add_argument("--cpu",action="store_true")
    a=p.parse_args()
    if not a.approve: p.error("Explicit approval required")
    if not a.request.is_file() or a.request.stat().st_size>20000: p.error("Invalid request")
    q=json.loads(a.request.read_text(encoding="utf-8-sig"))
    if not isinstance(q,dict) or not {"script","topic","aspect"}<=set(q) or set(q)-{"script","topic","aspect","caption_style","encoder_mode"} or q["topic"] not in TOPICS: p.error("Invalid request fields")
    if not 1<=len(a.material)<=8 or any(not x.is_file() or x.stat().st_size>45*1024*1024 for x in a.material) or sum(x.stat().st_size for x in a.material)>MAX_BYTES: p.error("Invalid media")
    n=None
    if a.narration:
        if not a.narration.is_file() or a.narration.stat().st_size>25*1024*1024: p.error("Invalid audio")
        n=(a.narration.name,a.narration.read_bytes())
    HISTORY.mkdir(parents=True,exist_ok=True)
    with FileLock(str(HISTORY/".render.lock"),timeout=0):
        out,report=run_integrated(q["script"],q["topic"],[(x.name,x.read_bytes()) for x in a.material],narration=n,profile_id=a.profile,aspect=q["aspect"],encoder_mode="cpu" if a.cpu else q.get("encoder_mode","auto"),caption_style=q.get("caption_style"),benchmark=a.benchmark,approved=True)
    print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
