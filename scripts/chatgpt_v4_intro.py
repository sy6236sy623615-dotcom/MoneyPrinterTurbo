"""Animated brand asset, encoded locally, with reusable content-addressed cache."""
import subprocess
from pathlib import Path
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image

def animate_intro(path,q):
    path=Path(path)
    with Image.open(path) as im: w,h=im.size
    if (w,h) not in ((1080,1920),(1920,1080),(1080,1080)): raise ValueError("Invalid brand card resolution")
    seconds=2
    bar_width=max(32,w//4)//2*2
    bar_height=max(4,h//180)//2*2
    vf=f"[0:v]scale={w}:{h},setsar=1,format=yuv420p[bg];[1:v]format=rgba,colorchannelmixer=aa=0.75[light];[bg][light]overlay=x='-overlay_w+(main_w+overlay_w)*min(t/1.7,1)':y='main_h*0.093':shortest=1,fade=t=in:st=0:d=0.3,format=yuv420p[v]"
    out=path.with_suffix(".motion.mp4")
    args=[get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-y","-loop","1","-framerate","24","-i",str(path),"-f","lavfi","-i",f"color=c=0xBFEFFF:s={bar_width}x{bar_height}:r=24:d={seconds}","-filter_complex_threads","1","-filter_complex",vf,"-map","[v]","-t",str(seconds),"-an","-c:v","libx264","-preset","veryfast","-threads","2","-pix_fmt","yuv420p","-movflags","+faststart",str(out)]
    subprocess.run(args,check=True,timeout=120,capture_output=True)
    return out
