"""Optional local model installer and ASR worker.
Run install only on the user's computer. No hosted inference, tokens or paid API.
"""
import argparse,json,os,sys,subprocess,shutil
from pathlib import Path

def run(args,env=None):
    subprocess.run(args,env=env,check=True)

def install_whisper(base):
    base=Path(base)
    if shutil.disk_usage(base).free<10*1024**3: raise RuntimeError("Whisper requires at least 10 GiB free for this setup")
    envdir=base/"optional-ai"/"whisper-venv"
    model=base/"optional-ai"/"whisper-base"
    py=envdir/"Scripts"/"python.exe"
    if not py.is_file(): run([sys.executable,"-m","venv",str(envdir)])
    env=os.environ.copy()
    env.update(HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    for k in ("HF_TOKEN","HUGGING_FACE_HUB_TOKEN"): env.pop(k,None)
    run([str(py),"-m","pip","--isolated","--disable-pip-version-check","install","--index-url","https://pypi.org/simple","faster-whisper==1.1.1","huggingface-hub==0.30.2"],env)
    code="""from huggingface_hub import HfApi,snapshot_download
import sys
repo='Systran/faster-whisper-base'
info=HfApi().model_info(repo,token=False)
license=getattr(info.card_data,'license',None)
if license not in ('mit','apache-2.0'): raise SystemExit('Model license not verified as allowed: '+str(license))
print('Model revision:',info.sha,'license:',license,flush=True)
snapshot_download(repo_id=repo,revision=info.sha,local_dir=sys.argv[1],token=False,allow_patterns=['config.json','model.bin','tokenizer.json','vocabulary.*','preprocessor_config.json','README.md'])
"""
    run([str(py),"-c",code,str(model)],env)
    env["HF_HUB_OFFLINE"]="1"
    run([str(py),"-c","from faster_whisper import WhisperModel;import sys;WhisperModel(sys.argv[1],device='cpu',compute_type='int8',local_files_only=True);print('PASS: Whisper model load (not speech recognition)')",str(model)],env)
    return {"python":str(py),"model":str(model)}

def worker(path,model,word_timestamps=False):
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    from faster_whisper import WhisperModel
    engine=WhisperModel(str(model),device="cpu",compute_type="int8",local_files_only=True)
    segments,_=engine.transcribe(str(path),language="zh",beam_size=3,vad_filter=True,word_timestamps=word_timestamps)
    print(json.dumps([{"start":s.start,"end":s.end,"text":s.text,**({"words":[{"start":w.start,"end":w.end,"text":w.word} for w in (s.words or []) if w.start is not None and w.end is not None]} if word_timestamps else {})} for s in segments],ensure_ascii=False))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["install","transcribe"])
    p.add_argument("path",type=Path)
    p.add_argument("--model",type=Path)
    p.add_argument("--words",action="store_true")
    args=p.parse_args()
    if args.mode=="install": print(json.dumps(install_whisper(args.path),ensure_ascii=False))
    else:
        if not args.model or not args.model.is_dir(): p.error("Local model directory required")
        worker(args.path,args.model,args.words)
