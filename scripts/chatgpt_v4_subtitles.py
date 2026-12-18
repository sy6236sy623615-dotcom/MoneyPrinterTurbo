"""Optional local-only transcription and stream-copy subtitle mux."""
import math
import subprocess
from pathlib import Path
from imageio_ffmpeg import get_ffmpeg_exe

def stamp(seconds):
    ms=round(seconds*1000)
    h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def srt_text(segments, duration):
    if not math.isfinite(duration) or duration<=0: raise ValueError("Invalid audio duration")
    rows=[];previous=0
    for seg in segments:
        a,b=float(seg["start"]),float(seg["end"])
        text=str(seg["text"]).strip().replace("\x00","")
        if not math.isfinite(a) or not math.isfinite(b): raise ValueError("Invalid subtitle timing")
        a=max(previous,0,round(a,3));b=min(duration,round(b,3))
        if not text or b<=a: continue
        rows.append(f"{len(rows)+1}\n{stamp(a)} --> {stamp(b)}\n{text}\n")
        previous=b
    if not rows: raise ValueError("沒有可用字幕")
    return "\n".join(rows)

def transcribe_local(path,model_dir,*,word_timestamps=False):
    from chatgpt_v4_audio import inspect_audio
    from chatgpt_stage4_ai import traditional
    path=Path(path); model=Path(model_dir).expanduser().resolve()
    if not model.is_dir() or not (model/"model.bin").is_file() or not (model/"config.json").is_file() or not (model/"tokenizer.json").is_file(): raise ValueError("請選擇完整本機 faster-whisper CTranslate2 模型資料夾（含 tokenizer.json）；不自動下載")
    duration=inspect_audio(path,max_seconds=610)["seconds"]
    # Local model directory only; no hub identifier or online model fallback.
    from chatgpt_stage4_job import BASE
    import json,os
    py=BASE/"optional-ai"/"whisper-venv"/"Scripts"/"python.exe"
    if py.is_file():
        env=os.environ.copy();env.update(HF_HUB_OFFLINE="1",PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
        result=subprocess.run([str(py),str(Path(__file__).with_name("chatgpt_v4_whisper_setup.py")),"transcribe",str(path),"--model",str(model),*(["--words"] if word_timestamps else [])],env=env,capture_output=True,encoding="utf-8",timeout=900,check=True)
        rows=json.loads(result.stdout)
        for row in rows:
            row["text"]=traditional(row["text"])
            for word in row.get("words",[]): word["text"]=traditional(word["text"])
    else:
        from faster_whisper import WhisperModel
        engine=WhisperModel(str(model),device="cpu",compute_type="int8",local_files_only=True)
        segments,_=engine.transcribe(str(path),language="zh",beam_size=3,vad_filter=True,word_timestamps=word_timestamps)
        rows=[{"start":s.start,"end":s.end,"text":traditional(s.text),**({"words":[{"start":w.start,"end":w.end,"text":traditional(w.word)} for w in (s.words or []) if w.start is not None and w.end is not None]} if word_timestamps else {})} for s in segments]
    return srt_text(rows,duration),rows

def mux_subtitles(video,srt,out):
    video,srt,out=map(Path,(video,srt,out))
    if out.resolve() in (video.resolve(),srt.resolve()): raise ValueError("不得覆寫原始影片")
    temp=out.with_name(out.stem+".tmp.mp4")
    try:
        args=[get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-y","-i",str(video),"-i",str(srt),"-map","0:v:0","-map","0:a:0?","-map","1:s:0","-c:v","copy","-c:a","copy","-c:s","mov_text","-metadata:s:s:0","language=zho","-disposition:s:0","default","-movflags","+faststart",str(temp)]
        subprocess.run(args,check=True,timeout=120,capture_output=True)
        from chatgpt_v4_outro import validate_decode
        validate_decode(temp,out.with_suffix(".decode.log"))
        temp.replace(out)
    finally:
        temp.unlink(missing_ok=True)
    return out
