"""Stage 4 local studio: validated edit controls, offline brand cards, and job history."""
import json
import math
import os
from pathlib import Path
import subprocess
import time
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
                brand="none",title="",bgm_volume=0.15,brand_outro=False,brand_style="technology",product_motion="standard",brand_visual="classic")
CHOICES = dict(aspect=("9:16","16:9","1:1"),voice_type=tuple(VOICES),
               transition=TRANSITIONS,motion=("static","zoom"),fit=("cover","contain"),
               subtitle_mode=("sentence","word_by_word"),subtitle_animation=("none","pop_spring"),
               subtitle_position=("top","center","bottom","two_thirds_bottom","safe_bottom"),
               brand=("none","sy"),brand_style=("technology","fire","flood"),brand_visual=("classic","premium","animated"),product_motion=("standard","push_in","pull_out","pan_left","pan_right"))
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
    if q["brand_visual"] in ("premium","animated"):
        from PIL import ImageFilter
        glow=Image.new("RGB",(w,h),"#101820")
        g=ImageDraw.Draw(glow)
        g.ellipse((-w//3,-h//4,int(w*.85),int(h*.55)),fill="#24495B")
        g.ellipse((int(w*.55),int(h*.45),int(w*1.45),int(h*1.15)),fill="#183A4B")
        im=glow.filter(ImageFilter.GaussianBlur(radius=max(12,min(w,h)//7)))
    d=ImageDraw.Draw(im)
    fontpath=ROOT/"resource"/"fonts"/"MicrosoftYaHeiBold.ttc"
    s=min(w,h)
    font=lambda n:ImageFont.truetype(str(fontpath),max(20,int(s*n)))
    if q["brand_visual"] in ("premium","animated"):
        for i in range(9):
            x=int(w*(.12+i*.095))
            d.line((x,int(h*.12),x+int(w*.025),int(h*.15)),fill="#367188",width=2)
        d.line((int(w*.15),int(h*.70),int(w*.85),int(h*.70)),fill="#46758A",width=2)
    for i in range(7):
        y=int(h*(.12+i*.025))
        d.line((int(w*.05),y,int(w*.20),y),fill="#254C5D",width=2)
        d.line((int(w*.80),y,int(w*.95),y),fill="#254C5D",width=2)
    d.rectangle((int(w*.05),int(h*.05),int(w*.95),int(h*.95)),outline="#44B6E8",width=max(3,s//200))
    d.rectangle((int(w*.08),int(h*.09),int(w*.92),int(h*.10)),fill="#44B6E8")
    d.text((w/2,h*.24),"翔越股份有限公司",font=font(.045),anchor="mm",fill="#FFFFFF")
    title="專業工藝・安全守護" if outro else (q["title"] or {"technology":"建築防護工藝","fire":"防火捲門","flood":"防水閘門"}[q["brand_style"]])
    lines=[title[i:i+10] for i in range(0,len(title),10)]
    for i,line in enumerate(lines):
        d.text((w/2,h*.43+(i-(len(lines)-1)/2)*s*.10),line,font=font(.075),anchor="mm",fill="#FFFFFF")
    d.text((w/2,h*.64),"科技防災美學",font=font(.05),anchor="mm",fill="#79CDEB")
    b=BytesIO();im.save(b,format="PNG")
    return ("outro.png" if outro else "brand.png",b.getvalue())

def cli_args(q, paths, music=None, narration=None):
    cmd=[sys.executable,"-X","utf8",str(ROOT/"cli.py"),
         "--video-script",q["script"],"--video-source","local",
         "--video-materials",",".join(str(p) for p in paths),
         "--video-aspect",q["aspect"],"--video-count","1","--video-concat-mode","sequential",
         "--video-fit-mode",q["fit"],"--video-transition-mode",q["transition"],
         "--image-motion",q["motion"],"--video-clip-duration",str(q["clip_duration"]),
         "--video-clip-speed",str(q["clip_speed"]),
         "--voice-name",VOICES[q["voice_type"]] if q["voice"] else "no-voice",
         "--voice-rate",str(q["voice_rate"]),"--stop-at","video",
         "--subtitle-enabled" if q["voice"] and narration is None else "--no-subtitle-enabled",
         "--subtitle-display-mode",q["subtitle_mode"],"--subtitle-animation",q["subtitle_animation"],
         "--subtitle-position","custom" if q["subtitle_position"]=="safe_bottom" else q["subtitle_position"],"--font-size",str(q["font_size"]),
         "--font-name","MicrosoftYaHeiBold.ttc","--text-fore-color","#FFFFFF","--stroke-color","#000000",
         "--stroke-width","3","--subtitle-background-enabled","--subtitle-background-color","#20282F","--rounded-subtitle-background","--bgm-type","custom" if music else "none"]
    if q["subtitle_position"]=="safe_bottom":
        cmd+=["--custom-position","80"]
    if narration is not None:
        cmd+=["--custom-audio-file",str(narration)]
    if music:
        cmd+=["--bgm-file",str(music),"--bgm-volume",str(q["bgm_volume"])]
    return cmd

def run_job(q, assets, music=None, *, output_root=None, progress=None, narration=None):
    started=time.monotonic()
    last_fraction=0.0
    last_phase=""
    def notify(phase, fraction=None, eta=None):
        nonlocal last_fraction,last_phase
        if fraction is not None and fraction>=last_fraction:
            last_fraction,last_phase=fraction,phase
        if progress: progress(last_phase or phase,last_fraction,time.monotonic()-started,eta)
    notify("檢查素材與設定",0.02)
    q=parse_job(json.dumps(q,ensure_ascii=False))
    if not 1<=len(assets)<=12 or sum(len(data) for _,data in assets)>MAX_BYTES:
        raise ValueError("選擇 1–12 個素材，總計不超過 150 MiB")
    if any(Path(name).suffix.lower() not in EXTS or not data for name,data in assets):
        raise ValueError("素材格式不支援或內容為空")
    if music and (Path(music[0]).suffix.lower() not in MUSIC or not 0<len(music[1])<=25*1024*1024):
        raise ValueError("音樂須為支援的格式，且不超過 25 MiB")
    if narration is not None and (Path(narration[0]).suffix.lower() not in MUSIC or not 0<len(narration[1])<=25*1024*1024):
        raise ValueError("本人旁白須為支援音訊格式，且不超過 25 MiB")
    if q["brand"]=="sy":
        assets=[brand_card(q),*assets]
    job=(Path(output_root) if output_root else HISTORY)/uuid4().hex
    incoming=job/"input"; incoming.mkdir(parents=True,exist_ok=False)
    recorded=None
    if narration is not None:
        from chatgpt_v4_audio import inspect_audio
        recorded=incoming/("narration"+Path(narration[0]).suffix.lower())
        recorded.write_bytes(narration[1])
        narration_info=inspect_audio(recorded)
        (job/"narration-check.json").write_text(json.dumps(narration_info,ensure_ascii=False,indent=2),encoding="utf-8")
    cache_stats={"hits":0,"misses":0}
    paths=[]
    photo_ext={".jpg",".jpeg",".png",".webp"}
    for i,(name,data) in enumerate(assets):
        path=incoming/(str(i)+Path(name).suffix.lower())
        path.write_bytes(data)
        if q["brand"]=="sy" and i==0 and q["brand_visual"]=="animated":
            from chatgpt_v4_intro import animate_intro
            from chatgpt_v4_perf import cached_motion
            path=cached_motion(path,q,animate_intro,BASE/"intro-v1",stats=cache_stats)
        elif q["product_motion"]!="standard" and path.suffix in photo_ext and not (q["brand"]=="sy" and i==0):
            notify(f"照片進階運鏡 {i+1}/{len(assets)}",0.05+0.15*(i/len(assets)))
            from chatgpt_v4_perf import cached_motion
            path=cached_motion(path,q,animate_photo,BASE,stats=cache_stats)
        paths.append(path)
    if any("," in str(p) for p in paths):
        raise ValueError("本機資料夾路徑不能包含逗號")
    track=None
    if music:
        directory=job/"storage"/"bgm";directory.mkdir(parents=True)
        track=directory/("user-music"+Path(music[0]).suffix.lower())
        track.write_bytes(music[1])
    meta={"created":datetime.now().isoformat(timespec="seconds"),"status":"rendering","title":q["title"] or q["script"][:25],"settings":q,"asset_count":len(assets),"music":bool(track),"recorded_narration":bool(recorded),"engine_revision":"v4-perf-1","cache_hits":cache_stats["hits"],"cache_misses":cache_stats["misses"],"phase_seconds":{"前置處理":round(time.monotonic()-started,2)}}
    manifest=job/"job.json"
    def save():
        temp=job/"job.tmp";temp.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8");temp.replace(manifest)
    save()
    from chatgpt_v4_perf import estimate_profile
    eta_profile=estimate_profile(job.parent,q,len(assets),bool(recorded),cache_hits=cache_stats["hits"],music=bool(track))
    meta["estimated_total_seconds"]=eta_profile
    phase_start=time.monotonic()
    last_label="影片引擎啟動"
    env=os.environ.copy();env.update(MPT_HOME=str(job),PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    log=job/"render.log"
    try:
        notify("影片引擎啟動",0.22)
        with log.open("wb") as out:
            with subprocess.Popen(cli_args(q,paths,track,recorded),cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT) as proc:
                while proc.poll() is None:
                    phase,fraction=read_phase(log)
                    now=time.monotonic()
                    if phase!=last_label:
                        meta["phase_seconds"][last_label]=round(now-phase_start,2)
                        phase_start=now;last_label=phase
                    remaining=eta_profile-time.monotonic()+started if eta_profile is not None else None
                    notify(phase,fraction,round(remaining) if remaining is not None and remaining>0 else None)
                    time.sleep(1)
                code=proc.returncode
        meta["phase_seconds"][last_label]=round(time.monotonic()-phase_start,2)
        outputs=list((job/"storage"/"tasks").glob("*/final-*.mp4"))
        if code or len(outputs)!=1 or outputs[0].stat().st_size==0:
            raise RuntimeError(f"渲染未通過，請查看本機紀錄：{log}")
        from moviepy import VideoFileClip
        if q["brand_outro"] and q["brand"]=="sy":
            notify("合成品牌片尾",0.93)
            from chatgpt_v4_outro import append_outro
            outro_start=time.monotonic()
            append_outro(outputs[0],brand_card(q,outro=True)[1],log)
            meta["phase_seconds"]["合成品牌片尾"]=round(time.monotonic()-outro_start,2)
        with VideoFileClip(str(outputs[0])) as clip:
            if (clip.w,clip.h)!=SIZES[q["aspect"]] or not clip.duration or not clip.get_frame(0).size:
                raise RuntimeError("輸出影片尺寸或解碼檢查失敗")
            if recorded is not None and clip.audio is None:
                raise RuntimeError("本人旁白音軌未通過檢查")
            if q["voice"] and recorded is None and (clip.audio is None or not (outputs[0].parent/"subtitle.srt").is_file()):
                raise RuntimeError("配音或字幕未通過檢查")
            meta.update(status="passed",wall_seconds=round(time.monotonic()-started,2),duration=clip.duration,resolution=[clip.w,clip.h],video=str(outputs[0].relative_to(job)))
        if recorded is not None:
            meta["output_audio"]=inspect_audio(outputs[0],max_seconds=610)
        if eta_profile is not None:
            meta["eta_absolute_error_seconds"]=round(abs(meta["wall_seconds"]-eta_profile),2)
        save()
        notify("影片完成",1.0,0)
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


def read_phase(log):
    try:
        with log.open("rb") as f:
            f.seek(max(0,log.stat().st_size-65536))
            tail=f.read().decode("utf-8",errors="replace").lower()
    except OSError:
        return "影片引擎處理中",0.22
    for term,label,pct in (("generating video:","成品影片渲染",.82),("combine_videos","合成素材",.65),("preprocess local materials","處理影片素材",.50),("generating subtitle","生成字幕",.42),("generating audio","語音配音",.33)):
        if term in tail: return label,pct
    return "影片引擎處理中",.22

def estimate_eta(root,q,elapsed):
    # Use comparable completed jobs only. Not a predicted deadline.
    import statistics
    values=[]
    for record,_ in history(root):
        s=record.get("settings",{})
        if s.get("aspect")==q["aspect"] and s.get("voice")==q["voice"] and s.get("product_motion")==q["product_motion"] and abs(len(s.get("script",""))-len(q["script"]))<=max(10,len(q["script"])*.25):
            if isinstance(record.get("wall_seconds"),(int,float)): values.append(record["wall_seconds"])
        if len(values)>=5: break
    if len(values)<3: return None
    estimate=statistics.median(values)-elapsed
    return round(estimate) if estimate>0 else None

def animate_photo(path,q):
    """Generate a real local motion clip, preserving aspect using a padded canvas."""
    from PIL import Image,ImageOps
    from imageio_ffmpeg import get_ffmpeg_exe
    mode=q["product_motion"]
    w,h=SIZES[q["aspect"]]
    w,h=w//2,h//2
    # Use a large padded canvas, allowing movement without stretching the product.
    with Image.open(path) as im:
        im=ImageOps.exif_transpose(im).convert("RGB")
        if min(im.size)<480: raise ValueError("產品照片至少需要 480×480")
        if q["fit"]=="cover":
            im=ImageOps.fit(im,(w*2,h*2))
        else:
            im=ImageOps.contain(im,(int(w*1.65),int(h*1.65)))
            canvas=Image.new("RGB",(w*2,h*2),"#20282F")
            canvas.paste(im,((canvas.width-im.width)//2,(canvas.height-im.height)//2));im=canvas
        normalized=path.with_suffix(".motion.png")
        im.save(normalized)
    frames=q["clip_duration"]*24
    t=f"(on/{max(1,frames-1)})"
    ease=f"({t}*{t}*(3-2*{t}))"
    if mode=="push_in": z=f"1.0+0.13*{ease}"
    elif mode=="pull_out": z=f"1.13-0.13*{ease}"
    else: z="1.13"
    x="iw/2-iw/zoom/2"
    if mode=="pan_left": x=f"(iw-iw/zoom)*(1-{ease})"
    if mode=="pan_right": x=f"(iw-iw/zoom)*{ease}"
    out=path.with_suffix(".motion.mp4")
    vf=f"zoompan=z='{z}':x='{x}':y='ih/2-ih/zoom/2':d={frames}:s={w}x{h}:fps=24"
    subprocess.run([get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-y","-i",str(normalized),"-vf",vf,"-frames:v",str(frames),"-c:v","libx264","-pix_fmt","yuv420p",str(out)],check=True)
    return out
