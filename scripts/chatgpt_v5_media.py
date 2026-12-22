"""Local depth compositor, original procedural score and output checks."""
import hashlib
import json
import subprocess
import wave

import numpy as np
from PIL import Image, ImageFilter, ImageOps, ImageDraw
from imageio_ffmpeg import get_ffmpeg_exe
from chatgpt_v5_director import ROOT
from chatgpt_v4_library import atomic_json
from chatgpt_v4_burn_subtitles import cues
from chatgpt_v4_audio import inspect_audio

DIGEST = "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"


def ff(*args):
    return subprocess.run([get_ffmpeg_exe(),"-nostdin","-v","error","-xerror","-y",
                           *map(str,args)],check=True,stdout=subprocess.PIPE,timeout=240).stdout


def digest(data):
    return hashlib.sha256(data).hexdigest()


def motion(path, seconds, aspect, style, test):
    """Move the unchanged source on a separate depth-shaded, defocused plate."""
    import onnxruntime as ort
    model = ROOT/"depth.onnx"
    cache = ROOT/"motion"
    cache.mkdir(exist_ok=True)
    key = digest(path.read_bytes()+str((DIGEST,seconds,aspect,style,test,3)).encode())
    out = cache/(key+".mp4")
    if out.exists() and out.stat().st_size:
        return out, True
    if digest(model.read_bytes()) != DIGEST:
        raise ValueError("景深模型完整性檢查失敗")
    w,h = {"9:16":(1080,1920),"1:1":(1080,1080),"16:9":(1920,1080)}[aspect]
    with Image.open(path) as source:
        if source.width*source.height > 32000000:
            raise ValueError("相片解析度超過上限")
        im = ImageOps.exif_transpose(source).convert("RGB")
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=4
    session=ort.InferenceSession(str(model),sess_options=opts,providers=["CPUExecutionProvider"])
    x=np.asarray(im.resize((518,518)),dtype=np.float32)/255
    x=((x-[.485,.456,.406])/[.229,.224,.225]).astype("float32")
    depth=session.run(None,{session.get_inputs()[0].name:x.transpose(2,0,1)[None]})[0].squeeze()
    del session
    if depth.ndim!=2 or not np.isfinite(depth).all() or np.ptp(depth)<1e-6:
        raise ValueError("景深估計無效")
    mask=Image.fromarray(((depth-depth.min())/np.ptp(depth)*180).astype("uint8"))
    mask.save(cache/(key+"-depth.png"))
    size=(w+100,h+100)
    bg=ImageOps.fit(im,size).filter(ImageFilter.GaussianBlur(21))
    shade=ImageOps.fit(mask,size).filter(ImageFilter.GaussianBlur(12))
    plate=Image.composite(bg,Image.new("RGB",size,"#101c2c"),shade)
    draw=ImageDraw.Draw(plate)
    for j in range(10):
        draw.line((0,h//3+j*2,w+100,h//4+j*2),fill=(26,65+j*5,102+j*7))
    plate.save(cache/(key+"-plate.png"))
    fg=ImageOps.contain(im,(w-60,h-130),Image.Resampling.LANCZOS)
    fg.save(cache/(key+"-fg.png"))
    n=round(seconds*24)
    shift=18 if style=="活力" else 12
    vf=(f"[0:v]crop={w}:{h}:x='50+42*cos(PI*n/{n})':y=50[bg];"
        f"[bg][1:v]overlay=x='(W-w)/2-{shift}*cos(PI*n/{n})':y='(H-h)/2':format=auto,format=yuv420p")
    temp=out.with_suffix(".tmp.mp4")
    ff("-loop",1,"-i",cache/(key+"-plate.png"),"-loop",1,"-i",cache/(key+"-fg.png"),
       "-filter_complex",vf,"-frames:v",n,"-r",24,"-c:v","libx264","-preset","veryfast","-crf",19,temp)
    temp.replace(out)
    return out, False


def score(plan,style):
    rate=24000
    seconds=plan[-1]["end"]
    root=ROOT/"music"
    root.mkdir(exist_ok=True)
    key=digest(str((style,[s["start"] for s in plan],seconds,2)).encode())
    path=root/(key+".wav")
    if path.exists() and path.with_suffix(".json").exists():
        return path
    t=np.arange(round(seconds*rate))/rate
    beat={"電影":.82,"教育":.75,"沉穩":.88,"活力":.45,"金屬":.52}.get(style,.625)
    index=(t/beat).astype(int)
    hz=110*2**(np.array([0,7,12,15,5,12,10,7])[index%8]/12)
    u=t%beat
    x=(np.sin(2*np.pi*hz*u)+.32*np.sin(4*np.pi*hz*u))*.041
    x*=np.sin(np.pi*u/beat)**2
    for shot in plan[1:]:
        a=round((shot["start"]-.15)*rate)
        v=t[:int(rate*.3)]
        x[a:a+len(v)]+=.035*np.sin(2*np.pi*(290*v+850*v*v))*np.hanning(len(v))
    x*=np.clip(np.minimum(t,seconds-t),0,1)
    with wave.open(str(path),"wb") as stream:
        stream.setparams((1,2,rate,0,"NONE","not compressed"))
        stream.writeframes((x*32767).astype("<i2").tobytes())
    atomic_json(path.with_suffix(".json"),dict(style=style,source="Local oscillator synthesis; no third-party samples",
                                             sha256=digest(path.read_bytes())))
    return path


def mix(raw,plan,spec,job):
    music=score(plan,spec["style"])
    out=job/"mix.mp4"
    vf=[]
    args=["-i",raw,"-i",music]
    # Render the technical label locally. No external font or network requests.
    if spec["test"]:
        from PIL import ImageFont
        label=Image.new("RGBA",(410,56),(5,15,25,216))
        font=ImageFont.truetype("msjh.ttc",28)
        ImageDraw.Draw(label).text((14,7),"技術測試  /  非正式產品畫面",font=font,fill="#ffd88b")
        label.save(job/"label.png")
        args+=["-i",job/"label.png"]
        vf=["[0:v][2:v]overlay=32:36[v]"]
    audio=("[0:a]acompressor=threshold=0.16:ratio=2:attack=10:release=120[voice];"
           "[voice][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.87:level=0:latency=1[a]")
    ff(*args,"-filter_complex",";".join([audio]+vf),"-map","[v]" if vf else "0:v","-map","[a]",
       "-c:v",*(["libx264","-preset","veryfast","-crf","18"] if vf else ["copy"]),"-c:a","aac","-b:a","192k",out)
    return out,music


def qa(movie, report, spec):
    from moviepy import VideoFileClip
    with VideoFileClip(str(movie)) as clip:
        dims=list(clip.size)
        duration=clip.duration
    expected={"9:16":[1080,1920],"16:9":[1920,1080],"1:1":[1080,1080]}[spec["aspect"]]
    if dims!=expected or abs(duration-spec["seconds"])>.08:
        raise ValueError("尺寸或片長偏差")
    data=ff("-i",movie,"-an","-vf","scale=96:54,format=gray","-f","rawvideo","-")
    frames=np.frombuffer(data,np.uint8).reshape(-1,96*54)
    if len(frames)!=24*spec["seconds"]:
        raise ValueError("影格數異常")
    flat=(frames.std(axis=1)<2)|(frames.mean(axis=1)<5)
    if np.convolve(flat.astype(int),np.ones(12,dtype=int)).max()>=12:
        raise ValueError("連續半秒空白或黑畫面")
    audio=inspect_audio(movie,max_seconds=61)
    if audio["peak"]>=.999 or abs(audio["seconds"]-duration)>.12:
        raise ValueError("音訊峰值或時間異常")
    rows=cues(report["srt_file"])
    words=json.loads((movie.parent/"word-timestamps.json").read_text("utf8"))
    if not words or not all(0<=a<b<=duration and any(w["start"]<b and w["end"]>a for w in words)
                            for a,b,_ in rows):
        raise ValueError("字幕與語音時間軸不符")
    if not all(any(a-.1<=w["start"]<=b+.1 for a,b,_ in rows) for w in words if w["text"].strip()):
        raise ValueError("有辨識詞沒有字幕")
    # Compare text against the approved script separately from ASR timing.
    if not report["steps"]["vision"]["selected_indices"] or not spec.get("rights"):
        raise ValueError("缺少素材來源與授權")
    if not all(report["steps"]["vision"]["reviews"][i]["eligible"]
               for i in report["steps"]["asset_order"]["content_indices"]):
        raise ValueError("素材未通過篩選")
    import re
    def compact(value):
        return re.sub(r"[^\w]", "",value)
    if compact("".join(t for _,_,t in rows))!=compact(spec["script"]):
        raise ValueError("字幕與文稿不一致，須人工複核")
    peaks=[]
    for a,b,_ in rows:
        midpoint=(a+b)/2
        def zone(path):
            raw=ff("-ss",midpoint,"-i",path,"-frames:v",1,"-an","-vf",
                   "scale=384:384,crop=384:200:0:184,format=gray","-f","rawvideo","-")
            return np.frombuffer(raw,np.uint8).astype(np.int16)
        diff=np.abs(zone(movie)-zone(report["soft_subtitle_file"]))
        peaks.append(int(np.count_nonzero(diff>32)))
    if min(peaks)<10:
        raise ValueError("字幕區無明顯像素差異")
    return dict(min_caption_pixels=min(peaks),frames=len(frames),flat_frames=int(flat.sum()),dimensions=list(map(int,dims)),
                duration=duration,audio=audio,cues=len(rows),words=len(words),
                scope="frame statistics, ASR timing and decoded signal; manual review required")
