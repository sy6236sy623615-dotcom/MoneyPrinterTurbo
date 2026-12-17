"""Stage 3 local studio: validated edit controls, offline brand cards, and job history."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime
from uuid import uuid4
from io import BytesIO

from chatgpt_local_job import BASE, ROOT, EXTS, MAX_BYTES

HISTORY = BASE / "production" / "jobs"
VOICES = {"female":"zh-TW-HsiaoChenNeural", "female2":"zh-TW-HsiaoYuNeural", "male":"zh-TW-YunJheNeural", "male_cn":"zh-CN-YunxiNeural"}
TRANSITIONS = ("none","fade-in","fade-out","slide-in","slide-out","zoom-in","zoom-out")
DEFAULTS = dict(aspect="9:16",voice=False,voice_type="female",voice_rate=1.0,
                transition="none",motion="zoom",clip_duration=5,clip_speed=1.0,
                fit="contain",subtitle_mode="sentence",subtitle_animation="none",
                subtitle_position="safe_bottom",font_size=52,
                brand="none",title="",bgm_volume=0.15,brand_outro=False)
CHOICES = dict(aspect=("9:16","16:9","1:1"),voice_type=tuple(VOICES),
               transition=TRANSITIONS,motion=("static","zoom"),fit=("cover","contain"),
               subtitle_mode=("sentence","word_by_word"),subtitle_animation=("none","pop_spring"),
               subtitle_position=("top","center","bottom","two_thirds_bottom","safe_bottom"),
               brand=("none","sy"))
RANGES = dict(voice_rate=(0.7,1.3),clip_duration=(2,15),clip_speed=(0.5,2.0),
              font_size=(32,90),bgm_volume=(0.0,0.5))
SIZES = {"9:16":(1080,1920),"16:9":(1920,1080),"1:1":(1080,1080)}
MUSIC = {".mp3",".wav",".m4a",".aac",".flac",".ogg"}

def parse_job(raw):
    if not isinstance(raw,str) or len(raw.encode("utf-8")) > 20000:
        raise ValueError("任務文字太長")
    data = json.loads(raw)
    if not isinstance(data,dict) or set(data) - (set(DEFAULTS)|{"script"}):
        raise ValueError("任務含未允許的欄位")
    q = {**DEFAULTS,**data}
    for name, limit, required in (("script",2000,True),("title",30,False)):
        val = q.get(name)
        if not isinstance(val,str) or len(val)>limit or "\x00" in val or (required and not val.strip()):
            raise ValueError(f"{name} 文字不正確")
        q[name] = val.strip()
    if type(q["voice"]) is not bool or type(q["brand_outro"]) is not bool:
        raise ValueError("配音及片尾設定必須為布林值")
    for name, allowed in CHOICES.items():
        if q[name] not in allowed:
            raise ValueError(f"{name} 選項不正確")
    for name,(lo,hi) in RANGES.items():
        x=q[name]
        if type(x) not in (int,float) or not math.isfinite(x) or not lo<=x<=hi:
            raise ValueError(f"{name} 超出範圍")
        if name in ("clip_duration","font_size") and type(x) is not int:
            raise ValueError(f"{name} 須為整數")
        if name not in ("clip_duration","font_size"):
            q[name]=float(x)
    return q

def brand_card(q, outro=False):
    from PIL import Image, ImageDraw, ImageFont
    w,h=SIZES[q["aspect"]]
    im=Image.new("RGB",(w,h),"#2B2C2C")
    d=ImageDraw.Draw(im)
    fontpath=ROOT/"resource"/"fonts"/"MicrosoftYaHeiBold.ttc"
    s=min(w,h)
    font=lambda n:ImageFont.truetype(str(fontpath),max(20,int(s*n)))
    d.rectangle((int(w*.05),int(h*.05),int(w*.95),int(h*.95)),outline="#44B6E8",width=max(3,s//200))
    d.rectangle((int(w*.08),int(h*.09),int(w*.92),int(h*.10)),fill="#44B6E8")
    d.text((w/2,h*.24),"翔越股份有限公司",font=font(.045),anchor="mm",fill="#FFFFFF")
    title="專業工藝・安全守護" if outro else (q["title"] or "建築防護工藝")
    lines=[title[i:i+10] for i in range(0,len(title),10)]
    for i,line in enumerate(lines):
        d.text((w/2,h*.43+(i-(len(lines)-1)/2)*s*.10),line,font=font(.075),anchor="mm",fill="#FFFFFF")
    d.text((w/2,h*.78),"科技防災美學",font=font(.05),anchor="mm",fill="#79CDEB")
    b=BytesIO();im.save(b,format="PNG")
    return ("outro.png" if outro else "brand.png",b.getvalue())

def cli_args(q, paths, music=None):
    cmd=[sys.executable,"-X","utf8",str(ROOT/"cli.py"),
         "--video-script",q["script"],"--video-source","local",
         "--video-materials",",".join(str(p) for p in paths),
         "--video-aspect",q["aspect"],"--video-count","1","--video-concat-mode","sequential",
         "--video-fit-mode",q["fit"],"--video-transition-mode",q["transition"],
         "--image-motion",q["motion"],"--video-clip-duration",str(q["clip_duration"]),
         "--video-clip-speed",str(q["clip_speed"]),
         "--voice-name",VOICES[q["voice_type"]] if q["voice"] else "no-voice",
         "--voice-rate",str(q["voice_rate"]),"--stop-at","video",
         "--subtitle-enabled" if q["voice"] else "--no-subtitle-enabled",
         "--subtitle-display-mode",q["subtitle_mode"],"--subtitle-animation",q["subtitle_animation"],
         "--subtitle-position","custom" if q["subtitle_position"]=="safe_bottom" else q["subtitle_position"],"--font-size",str(q["font_size"]),
         "--font-name","MicrosoftYaHeiBold.ttc","--text-fore-color","#FFFFFF","--stroke-color","#000000",
         "--stroke-width","3","--subtitle-background-enabled","--subtitle-background-color","#20282F","--rounded-subtitle-background","--bgm-type","custom" if music else "none"]
    if q["subtitle_position"]=="safe_bottom":
        cmd+=["--custom-position","80"]
    if music:
        cmd+=["--bgm-file",str(music),"--bgm-volume",str(q["bgm_volume"])]
    return cmd

def run_job(q, assets, music=None, *, output_root=None):
    q=parse_job(json.dumps(q,ensure_ascii=False))
    if not 1<=len(assets)<=12 or sum(len(data) for _,data in assets)>MAX_BYTES:
        raise ValueError("選擇 1–12 個素材，總計不超過 150 MiB")
    if any(Path(name).suffix.lower() not in EXTS or not data for name,data in assets):
        raise ValueError("素材格式不支援或內容為空")
    if music and (Path(music[0]).suffix.lower() not in MUSIC or not 0<len(music[1])<=25*1024*1024):
        raise ValueError("音樂須為支援的格式，且不超過 25 MiB")
    if q["brand"]=="sy":
        assets=[brand_card(q),*assets]
    job=(Path(output_root) if output_root else HISTORY)/uuid4().hex
    incoming=job/"input"; incoming.mkdir(parents=True,exist_ok=False)
    paths=[]
    for i,(name,data) in enumerate(assets):
        path=incoming/(str(i)+Path(name).suffix.lower())
        path.write_bytes(data);paths.append(path)
    if any("," in str(p) for p in paths):
        raise ValueError("本機資料夾路徑不能包含逗號")
    track=None
    if music:
        directory=job/"storage"/"bgm";directory.mkdir(parents=True)
        track=directory/("user-music"+Path(music[0]).suffix.lower())
        track.write_bytes(music[1])
    meta={"created":datetime.now().isoformat(timespec="seconds"),"status":"rendering","title":q["title"] or q["script"][:25],"settings":q,"asset_count":len(assets),"music":bool(track)}
    manifest=job/"job.json"
    def save():
        temp=job/"job.tmp";temp.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8");temp.replace(manifest)
    save()
    env=os.environ.copy();env.update(MPT_HOME=str(job),PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    log=job/"render.log"
    try:
        with log.open("wb") as out:
            result=subprocess.run(cli_args(q,paths,track),cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT,check=False)
        outputs=list((job/"storage"/"tasks").glob("*/final-*.mp4"))
        if result.returncode or len(outputs)!=1 or outputs[0].stat().st_size==0:
            raise RuntimeError(f"渲染未通過，請查看本機紀錄：{log}")
        from moviepy import VideoFileClip
        if q["brand_outro"] and q["brand"]=="sy":
            from moviepy import ImageClip, concatenate_videoclips
            import numpy as np
            from PIL import Image
            outro_image=np.array(Image.open(BytesIO(brand_card(q,outro=True)[1])).convert("RGB"))
            original=outputs[0]
            temp=original.with_name("outro-render.mp4")
            with VideoFileClip(str(original)) as source, ImageClip(outro_image).with_duration(2) as end:
                with concatenate_videoclips([source,end],method="compose") as combined:
                    combined.write_videofile(str(temp),fps=source.fps,codec="libx264",audio_codec="aac",logger=None)
            temp.replace(original)
        with VideoFileClip(str(outputs[0])) as clip:
            if (clip.w,clip.h)!=SIZES[q["aspect"]] or not clip.duration or not clip.get_frame(0).size:
                raise RuntimeError("輸出影片尺寸或解碼檢查失敗")
            if q["voice"] and (clip.audio is None or not (outputs[0].parent/"subtitle.srt").is_file()):
                raise RuntimeError("配音或字幕未通過檢查")
            meta.update(status="passed",duration=clip.duration,resolution=[clip.w,clip.h],video=str(outputs[0].relative_to(job)))
        save()
        return outputs[0]
    except Exception:
        meta["status"]="failed";save();raise

def history(root=HISTORY):
    result=[]
    for p in sorted(Path(root).glob("*/job.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            record=json.loads(p.read_text(encoding="utf-8"))
            if record.get("status")=="passed":
                video=(p.parent/record["video"]).resolve()
                if not video.is_relative_to(p.parent.resolve()) or not video.is_file():
                    continue
                result.append((record,video))
        except (OSError,ValueError,KeyError,TypeError):
            continue
    # Include successful Stage 2 jobs, which do not have manifests.
    for video in sorted(Path(root).glob("*/storage/tasks/*/final-*.mp4"),key=lambda p:p.stat().st_mtime,reverse=True):
        job=video.parents[3]
        if not (job/"job.json").exists():
            result.append(({"title":"第二階段本機影片","status":"legacy","created":datetime.fromtimestamp(video.stat().st_mtime).isoformat(timespec="seconds")},video))
    return sorted(result,key=lambda x:x[0].get("created",""),reverse=True)
