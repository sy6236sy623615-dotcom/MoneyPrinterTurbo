"""Optional loopback GPT-SoVITS v2 adapter and local reference profiles.
No model download, training, cloud API, or model weight switching.
"""
import json
import re
import tempfile
from pathlib import Path
from uuid import uuid4
import subprocess
from imageio_ffmpeg import get_ffmpeg_exe
from chatgpt_stage3_sources import local_session
from chatgpt_v4_audio import inspect_audio

def create_profile(base,name,recording,transcript,*,consent=False):
    if consent is not True: raise ValueError("需確認本人或授權聲音")
    if not isinstance(name,str) or not 1<=len(name.strip())<=40: raise ValueError("名稱不正確")
    if not isinstance(transcript,str) or not 1<=len(transcript.strip())<=300: raise ValueError("請填寫錄音逐字稿")
    filename,data=recording
    suffix=Path(filename).suffix.lower()
    if suffix not in (".wav",".mp3",".m4a",".aac",".flac",".ogg") or not 0<len(data)<=25*1024*1024: raise ValueError("音檔不正確")
    root=Path(base)/"private-voice-profiles"
    with tempfile.TemporaryDirectory(prefix="mpt-reference-") as d:
        src=Path(d)/("input"+suffix);src.write_bytes(data)
        info=inspect_audio(src,max_seconds=10)
        if info["seconds"]<3: raise ValueError("參考錄音需 3 至 10 秒")
        out=Path(d)/"reference.wav"
        subprocess.run([get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-y","-i",str(src),"-vn","-ar","32000","-ac","1","-c:a","pcm_s16le",str(out)],check=True,timeout=30)
        info=inspect_audio(out,max_seconds=10)
        identity=uuid4().hex
        folder=root/identity;folder.mkdir(parents=True,exist_ok=False)
        (folder/"reference.wav").write_bytes(out.read_bytes())
        record={"id":identity,"name":name.strip(),"transcript":transcript.strip(),"consent":True,"kind":"reference_only_not_trained","seconds":info["seconds"]}
        (folder/"profile.json").write_text(json.dumps(record,ensure_ascii=False),encoding="utf-8")
        return record

def profiles(base):
    items=[]
    for path in (Path(base)/"private-voice-profiles").glob("*/profile.json"):
        try:
            data=json.loads(path.read_text(encoding="utf-8"))
            if re.fullmatch("[0-9a-f]{32}",data["id"]) and path.parent.name==data["id"] and data.get("consent") is True and (path.parent/"reference.wav").is_file():
                items.append(data)
        except (ValueError,OSError,KeyError,TypeError): continue
    return items

def synthesize(base,identity,text,*,consent=False):
    if consent is not True: raise ValueError("需確認語音使用權")
    if not isinstance(text,str) or not 1<=len(text.strip())<=500: raise ValueError("旁白限 500 字")
    record=next((x for x in profiles(base) if x["id"]==identity),None)
    if record is None: raise ValueError("找不到本機聲音設定")
    reference=(Path(base)/"private-voice-profiles"/identity/"reference.wav").resolve()
    payload={"text":text.strip(),"text_lang":"zh","ref_audio_path":str(reference),"prompt_text":record["transcript"],"prompt_lang":"zh","text_split_method":"cut5","batch_size":1,"media_type":"wav","streaming_mode":False}
    # Requires separately installed, trusted GPT-SoVITS api_v2 service on this computer.
    with local_session() as s:
        with s.post("http://127.0.0.1:9880/tts",json=payload,stream=True,timeout=(5,180),allow_redirects=False) as res:
            if res.status_code!=200: raise RuntimeError("本機 GPT-SoVITS v2 語音服務未通過")
            data=bytearray()
            for chunk in res.iter_content(65536):
                data.extend(chunk)
                if len(data)>25*1024*1024: raise ValueError("語音輸出過大")
    with tempfile.TemporaryDirectory(prefix="mpt-gpt-sovits-") as d:
        audio=Path(d)/"generated.wav";audio.write_bytes(data)
        info=inspect_audio(audio,max_seconds=600)
    return bytes(data),info
