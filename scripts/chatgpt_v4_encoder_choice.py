"""Local paired encoder timing history. No forced GPU when evidence is missing."""
import json,math,statistics
from pathlib import Path
from uuid import uuid4
from filelock import FileLock
CPU="libx264";GPU="h264_nvenc"
def cohort(aspect,seconds,scenes,video_count):
    # Conservative duration and motion cohorts. Do not infer results for other workloads.
    bucket="15" if seconds<=17 else "30" if seconds<=35 else "60"
    return f"v1:{aspect}:{bucket}:{scenes}:{video_count}"

def read_samples(base,key):
    root=Path(base)/"encoder-bench-v1"
    rows=[]
    for p in root.glob("*.json"):
        try:
            row=json.loads(p.read_text(encoding="utf-8"))
            if row.get("cohort")!=key: continue
            a,b=row[CPU],row[GPU]
            if all(type(v) in (float,int) and math.isfinite(v) and v>0 for v in (a,b)): rows.append((p.stat().st_mtime,a,b))
        except (ValueError,KeyError,TypeError,OSError): pass
    return sorted(rows,reverse=True)[:12]

def choose(base,key,gpu_available,mode):
    if mode not in ("auto","cpu","gpu"): raise ValueError("Invalid encoder mode")
    if mode=="cpu" or not gpu_available: return CPU,"CPU requested or hardware unavailable"
    if mode=="gpu": return GPU,"GPU explicitly requested"
    rows=read_samples(base,key)
    if len(rows)<2: return CPU,"Conservative CPU default; fewer than two comparable paired trials"
    ratios=[b/a for _,a,b in rows]
    ratio=statistics.median(ratios)
    if ratio<.95: return GPU,f"Median GPU/CPU time ratio {ratio:.3f}; {len(rows)} paired trials"
    return CPU,f"Median GPU/CPU time ratio {ratio:.3f}; {len(rows)} paired trials"

def record(base,key,first,second):
    if {first["encoder"],second["encoder"]}!={CPU,GPU}: return
    root=Path(base)/"encoder-bench-v1";root.mkdir(parents=True,exist_ok=True)
    row={"cohort":key,first["encoder"]:first["wall_seconds"],second["encoder"]:second["wall_seconds"]}
    with FileLock(str(root/".lock"),timeout=10):
        (root/(uuid4().hex+".json")).write_text(json.dumps(row),encoding="utf-8")
        files=sorted(root.glob("*.json"),key=lambda p:p.stat().st_mtime)
        for p in files[:-240]: p.unlink(missing_ok=True)
