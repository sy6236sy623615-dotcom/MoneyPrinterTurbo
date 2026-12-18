"""Local terminal agent entry. No listener, remote commands, or automatic job execution."""
import argparse
import json
from pathlib import Path
from filelock import FileLock
from chatgpt_stage4_job import HISTORY, MAX_BYTES, MUSIC, EXTS, parse_job, run_job

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--request",type=Path,required=True)
    p.add_argument("--material",type=Path,action="append",required=True)
    p.add_argument("--music",type=Path)
    p.add_argument("--narration",type=Path,help="Explicitly approved local recording")
    p.add_argument("--approve",action="store_true",help="Confirm local paths, rights and optional Edge TTS transmission")
    args=p.parse_args()
    if not args.approve: p.error("Explicit user approval required")
    if args.request.stat().st_size>20000: p.error("Request too large")
    q=parse_job(args.request.read_text(encoding="utf-8-sig"))
    paths=args.material
    if not 1<=len(paths)<=12 or any(not x.is_file() or x.suffix.lower() not in EXTS for x in paths) or sum(x.stat().st_size for x in paths)>MAX_BYTES:
        p.error("Invalid local materials or size")
    track=None
    if args.music:
        if not args.music.is_file() or args.music.suffix.lower() not in MUSIC or args.music.stat().st_size>25*1024*1024: p.error("Invalid music")
        track=(args.music.name,args.music.read_bytes())
    narration=None
    if args.narration:
        if not args.narration.is_file() or args.narration.suffix.lower() not in MUSIC or not 0<args.narration.stat().st_size<=25*1024*1024: p.error("Invalid local narration")
        narration=(args.narration.name,args.narration.read_bytes())
    HISTORY.mkdir(parents=True,exist_ok=True)
    def report(phase,fraction,elapsed,eta):
        print(json.dumps(dict(phase=phase,phase_progress=fraction,elapsed_seconds=round(elapsed),estimated_remaining=eta),ensure_ascii=False),flush=True)
    with FileLock(str(HISTORY/".render.lock"),timeout=0):
        out=run_job(q,[(x.name,x.read_bytes()) for x in paths],track,progress=report,narration=narration)
    print(json.dumps({"status":"passed","file":str(out)},ensure_ascii=False),flush=True)
if __name__=="__main__":
    main()
