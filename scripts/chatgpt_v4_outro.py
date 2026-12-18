"""Append an exact two-second brand card using FFmpeg, not MoviePy frame seeking."""
from pathlib import Path
import subprocess
from imageio_ffmpeg import get_ffmpeg_exe
from moviepy import VideoFileClip

def checked(args,log):
    with Path(log).open("ab") as out:
        subprocess.run([get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error",*args],stdout=out,stderr=subprocess.STDOUT,check=True)

def validate_decode(video,log):
    checked(["-xerror","-err_detect","explode","-i",str(video),"-map","0:v:0","-map","0:a:0?","-f","null","-"],log)

def append_outro(original,card,log):
    original=Path(original)
    png=original.with_name("brand-outro.png")
    png.write_bytes(card)
    tmp=original.with_name("outro-render.mp4")
    with VideoFileClip(str(original)) as clip:
        fps=f"{clip.fps:.6f}"
        w,h=clip.w,clip.h
        duration=clip.duration
        has_audio=clip.audio is not None
    filters=f"[0:v]fps={fps},setsar=1,setpts=PTS-STARTPTS,format=yuv420p[v0];[1:v]scale={w}:{h},fps={fps},setsar=1,setpts=PTS-STARTPTS,format=yuv420p[v1];[v0][v1]concat=n=2:v=1:a=0[v]"
    args=["-y","-i",str(original),"-loop","1","-framerate",fps,"-t","2","-i",str(png),"-filter_complex_threads","1","-filter_complex",filters,"-map","[v]","-c:v","libx264","-pix_fmt","yuv420p","-r",fps]
    if has_audio:
        args+=["-map","0:a:0","-af","apad=pad_dur=2","-c:a","aac"]
    args+=["-t",str(duration+2),"-movflags","+faststart",str(tmp)]
    try:
        checked(args,log)
        validate_decode(tmp,log)
        with VideoFileClip(str(tmp)) as clip:
            if abs(clip.duration-duration-2)>0.15 or (clip.audio is not None)!=has_audio:
                raise RuntimeError("Outro duration or audio track validation failed")
        tmp.replace(original)
    finally:
        tmp.unlink(missing_ok=True)
