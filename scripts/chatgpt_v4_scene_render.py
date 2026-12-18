"""Render approved scene assets in exact frame order, separate from existing V4 engine."""
import json, math, subprocess, time
from pathlib import Path
from uuid import uuid4
from imageio_ffmpeg import get_ffmpeg_exe
from moviepy import VideoFileClip
from chatgpt_stage4_job import BASE, EXTS, MAX_BYTES, MUSIC, SIZES
from chatgpt_v4_outro import validate_decode
from chatgpt_v4_audio import inspect_audio

FPS=24
def ff(args,log):
    with log.open("ab") as out:
        subprocess.run([get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-y",*args],stdout=out,stderr=subprocess.STDOUT,timeout=600,check=True)

def frame_counts(scenes):
    if not isinstance(scenes,list) or not 1<=len(scenes)<=8: raise ValueError("需 1–8 段分鏡")
    end=0; counts=[]
    for i,s in enumerate(scenes,1):
        if not isinstance(s,dict) or s.get("scene")!=i: raise ValueError("分鏡順序不正確")
        a,b=s["start"],s["end"]
        if type(a) not in (int,float) or type(b) not in (int,float) or not math.isfinite(a) or not math.isfinite(b) or abs(a-end)>.01 or b<=a or b>60: raise ValueError("分鏡時間不正確")
        n=round(b*FPS)-round(a*FPS)
        if n<1: raise ValueError("分鏡太短")
        counts.append(n);end=b
    return counts

def render_scenes(scenes,assets,aspect="9:16",narration=None,*,approved=False,root=None,encoder="libx264",narration_delay=0,cinematic=False):
    if encoder not in ("libx264","h264_nvenc"): raise ValueError("Unsupported encoder")
    if type(narration_delay) not in (int,float) or not math.isfinite(narration_delay) or not 0<=narration_delay<=5: raise ValueError("Invalid narration delay")
    encode=["-c:v","libx264","-preset","veryfast","-crf","20","-threads","2"] if encoder=="libx264" else ["-c:v","h264_nvenc","-preset","p4","-rc","vbr","-cq","20","-b:v","0"]
    if approved is not True: raise ValueError("必須確認素材及聲音使用權")
    counts=frame_counts(scenes)
    if aspect not in SIZES or len(assets)!=len(counts) or sum(len(data) for _,data in assets)>MAX_BYTES: raise ValueError("每段需一份素材，總計最多150 MiB")
    if any(Path(name).suffix.lower() not in EXTS or not data for name,data in assets): raise ValueError("素材格式不正確")
    start=time.monotonic(); job=Path(root or BASE/"scene-renders")/uuid4().hex;job.mkdir(parents=True)
    log=job/"render.log";w,h=SIZES[aspect]; total=sum(counts)/FPS
    if narration:
        name,data=narration
        if Path(name).suffix.lower() not in MUSIC or not 0<len(data)<=25*1024*1024: raise ValueError("旁白格式或容量不正確")
        voice=job/("voice"+Path(name).suffix.lower());voice.write_bytes(data)
        info=inspect_audio(voice,max_seconds=61)
        if info["seconds"]+narration_delay>total+.05: raise ValueError("旁白長於分鏡，請調整時間；不自動截斷")
    clips=[]; timings=[]
    for i,((name,data),n) in enumerate(zip(assets,counts)):
        t=time.monotonic(); suffix=Path(name).suffix.lower();source=job/(f"asset-{i}"+suffix);source.write_bytes(data)
        out=job/f"scene-{i}.mp4"
        vf=f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x20282F,setsar=1,fps={FPS},format=yuv420p"
        args=["-loop","1","-framerate",str(FPS)] if suffix in (".jpg",".jpeg",".png",".webp") else ["-stream_loop","-1"]
        if cinematic:
            if args[0]=="-loop" and scenes[i].get("kind")=="content":
                # Oversample before centring to reduce rounding jitter on slow moves.
                progress=f"(1-cos(PI*on/{max(1,n-1)}))/2"
                zoom=f"1+0.055*{progress}" if i%2 else f"1.055-0.055*{progress}"
                vf+=f",scale=iw*2:ih*2,zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={n}:s={w}x{h}:fps={FPS}"
                # Keep the image loop so the upstream fps filter can flush a frame.
            fade=min(6 if scenes[i].get("kind") in ("intro","outro") else 3,n//4)
            if fade:
                vf+=f",fade=in:s=0:n={fade},fade=out:s={n-fade}:n={fade}"
        ff([*args,"-i",str(source),"-map","0:v:0","-an","-vf",vf,"-frames:v",str(n),*encode,"-pix_fmt","yuv420p",str(out)],log)
        with VideoFileClip(str(out)) as clip:
            if (clip.w,clip.h)!=(w,h) or abs(clip.duration-n/FPS)>.06: raise RuntimeError("分鏡輸出長度錯誤")
        clips.append(out);timings.append(round(time.monotonic()-t,3))
    concat=job/"concat.txt";concat.write_text("\n".join("file '"+p.name+"'" for p in clips),encoding="ascii")
    output=job/"final-scenes.mp4"
    args=["-f","concat","-safe","1","-i",str(concat)]
    if narration: args+=["-i",str(voice),"-map","0:v:0","-map","1:a:0","-c:a","aac","-af",f"adelay={round(narration_delay*1000)}:all=1,apad"]
    else: args+=["-map","0:v:0","-an"]
    ff([*args,"-c:v","copy","-t",str(total),"-movflags","+faststart",str(output)],log)
    validate_decode(output,log)
    with VideoFileClip(str(output)) as clip:
        if abs(clip.duration-total)>.1 or (clip.w,clip.h)!=(w,h): raise RuntimeError("成品時間或尺寸不正確")
        if narration and clip.audio is None: raise RuntimeError("旁白遺失")
    report={"cinematic":cinematic,"status":"passed","scope":"ordered scene render and full decode; visual quality and narration synchronization require review","seconds":total,"resolution":[w,h],"wall_seconds":round(time.monotonic()-start,3),"scene_seconds":timings,"frames_per_scene":counts,"audio":bool(narration),"encoder":encoder,"narration_delay_seconds":narration_delay,"file":str(output)}
    if narration: report["audio_check"]=inspect_audio(output,max_seconds=61)
    (job/"scene-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return output,report
