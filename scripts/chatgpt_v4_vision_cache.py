"""Persistent local vision result cache; model digest, source and prompt code invalidate results."""
import hashlib, json, os, time
from pathlib import Path
from uuid import uuid4
from filelock import FileLock
from chatgpt_stage3_sources import OLLAMA,local_session
MAX_ENTRIES=2000
def model_digest(model):
    try:
        with local_session() as s:
            res=s.get(OLLAMA+"/api/tags",timeout=5,allow_redirects=False)
            if res.status_code!=200: return None
            for row in res.json().get("models",[]):
                digest=row.get("digest")
                if row.get("name")==model and isinstance(digest,str) and len(digest)>=32 and not row.get("remote_host"):
                    return digest
    except Exception: pass
    return None

def valid(row):
    if not isinstance(row,dict) or type(row.get("score")) is not int or not 0<=row["score"]<=100 or row.get("manual_review_required") is not True: return False
    frames=row.get("frames")
    return isinstance(frames,list) and 1<=len(frames)<=3 and all(isinstance(f,dict) and type(f.get("score")) is int and 0<=f["score"]<=100 and type(f.get("uncertain")) is bool and isinstance(f.get("description"),str) for f in frames)

def cached_review(path,model,topic,base,review,digest):
    if not digest: return review(path,model,topic),False
    root=Path(base)/"vision-cache-v1";root.mkdir(parents=True,exist_ok=True)
    revision=hashlib.sha256(Path(__file__).with_name("chatgpt_v4_storyboard.py").read_bytes()).hexdigest()
    h=hashlib.sha256()
    h.update(json.dumps([revision,digest,model,topic,Path(path).suffix.lower()],ensure_ascii=False).encode())
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    target=root/(h.hexdigest()+".json")
    with FileLock(str(root/".lock"),timeout=240):
        if target.is_file():
            try:
                row=json.loads(target.read_text(encoding="utf-8"))
                if valid(row) and row.get("model")==model:
                    os.utime(target,None);return row,True
            except (ValueError,OSError): pass
        row=review(path,model,topic)
        if valid(row):
            temp=root/(uuid4().hex+".tmp")
            try:
                temp.write_text(json.dumps(row,ensure_ascii=False),encoding="utf-8");temp.replace(target)
            finally: temp.unlink(missing_ok=True)
            files=sorted(root.glob("*.json"),key=lambda p:p.stat().st_mtime)
            for p in files[:-MAX_ENTRIES]: p.unlink(missing_ok=True)
        return row,False

def clear_cache(base):
    root=Path(base)/"vision-cache-v1";root.mkdir(parents=True,exist_ok=True)
    with FileLock(str(root/".lock"),timeout=5):
        files=list(root.glob("*.json"))
        for p in files: p.unlink()
    return len(files)
