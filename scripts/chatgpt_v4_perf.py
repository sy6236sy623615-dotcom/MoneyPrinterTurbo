"""Bounded local motion cache and comparable-history runtime estimates."""
import hashlib
import json
import math
import shutil
import statistics
import os
from pathlib import Path
from filelock import FileLock

CACHE_LIMIT=512*1024*1024
FIELDS=("aspect","fit","product_motion","clip_duration")
ETA_FIELDS=("aspect","voice","voice_type","voice_rate","product_motion","clip_duration","clip_speed","transition","brand","brand_outro","brand_visual","fit")
def cached_motion(path,q,render,base,stats=None):
    root=Path(base)/"motion-cache-v1"
    root.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(path.read_bytes()+json.dumps({k:q[k] for k in FIELDS},sort_keys=True).encode()).hexdigest()
    cached=root/(key+".mp4")
    output=path.with_suffix(".motion.mp4")
    with FileLock(str(root/".lock"),timeout=120):
        if cached.is_file() and cached.stat().st_size>0:
            shutil.copyfile(cached,output)
            os.utime(cached,None)
            if stats is not None: stats['hits']=stats.get('hits',0)+1
            return output
        if stats is not None: stats['misses']=stats.get('misses',0)+1
        result=render(path,q)
        if result.stat().st_size<=CACHE_LIMIT:
            temporary=root/(key+".tmp")
            try:
                shutil.copyfile(result,temporary)
                temporary.replace(cached)
            finally:
                temporary.unlink(missing_ok=True)
            files=sorted(root.glob("*.mp4"),key=lambda p:p.stat().st_mtime)
            total=sum(p.stat().st_size for p in files)
            for p in files:
                if total<=CACHE_LIMIT: break
                total-=p.stat().st_size;p.unlink()
        return result

def estimate_profile(root,q,asset_count,recorded,cache_hits=0,music=False):
    # Sample only matching rendering options and similar script length.
    candidates=[]
    for p in Path(root).glob("*/job.json"):
        try:
            record=json.loads(p.read_text(encoding="utf-8"))
            s=record["settings"];seconds=record["wall_seconds"]
            if record.get("status")!="passed" or record.get("engine_revision")!="v4-perf-1": continue
            if record.get("asset_count")!=asset_count or record.get("recorded_narration")!=recorded: continue
            if record.get("cache_hits",0)!=cache_hits or record.get("music",False)!=music: continue
            if recorded: continue # recording durations vary; no misleading estimate
            if any(s.get(k)!=q.get(k) for k in ETA_FIELDS): continue
            if abs(len(s.get("script",""))-len(q["script"]))>max(10,len(q["script"])*.20): continue
            if type(seconds) not in (float,int) or not math.isfinite(seconds) or seconds<=0: continue
            candidates.append((p.stat().st_mtime,seconds))
        except (ValueError,KeyError,TypeError,OSError): continue
    values=[n for _,n in sorted(candidates,reverse=True)[:10]]
    if len(values)<3: return None
    return statistics.median(values)
