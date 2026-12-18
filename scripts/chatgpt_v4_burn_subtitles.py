"""Burn readable Traditional Chinese subtitles into a copy of a local MP4."""
import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import ImageFont

def cues(srt):
    pattern=r"(?m)^(\d\d:\d\d:\d\d,\d{3})\s+-->\s+(\d\d:\d\d:\d\d,\d{3})[^\n]*\n(.+?)(?=\n\s*\n|\Z)"
    def sec(t):
        h,m,s=t.replace(",",".").split(":")
        return int(h)*3600+int(m)*60+float(s)
    rows=[(sec(a),sec(b),t.strip()) for a,b,t in re.findall(pattern,Path(srt).read_text(encoding="utf-8-sig").replace("\r\n","\n"),re.S|re.M)]
    if not rows or any(b<=a or not t for a,b,t in rows): raise ValueError("SRT has no valid subtitle cues")
    return rows

def burn_subtitles(video,srt,out,font=None,*,style=None,words=None,stats=None):
    from chatgpt_v4_caption_style import settings,balanced_lines,decorate,ass_color,timed_highlights
    q=settings(style)
    from moviepy import VideoFileClip
    from chatgpt_v4_outro import validate_decode
    video,srt,out=map(lambda x:Path(x).resolve(),(video,srt,out))
    if out in (video,srt) or out.exists(): raise ValueError("Choose a new output filename; originals are preserved")
    rows=cues(srt)
    with VideoFileClip(str(video)) as clip:
        w,h=clip.w,clip.h;duration=clip.duration;audio=clip.audio is not None
    if max(b for a,b,t in rows)>duration+.1: raise ValueError("Subtitle exceeds video duration")
    root=Path(__file__).resolve().parents[1]
    candidates=[Path(font)] if font else [Path(os.environ.get("WINDIR",r"C:\Windows"))/"Fonts"/"msjh.ttc",root/"resource/fonts/MicrosoftYaHeiBold.ttc"]
    chosen=next((p for p in candidates if p.is_file()),None)
    if not chosen: raise RuntimeError("No supported Chinese font found")
    family=ImageFont.truetype(str(chosen),size=32).getname()[0]
    if any(x in family for x in ",\r\n"): raise ValueError("Invalid font family")
    def ass_time(s):
        ticks=round(s*100)
        h,ticks=divmod(ticks,360000);m,ticks=divmod(ticks,6000);s,ticks=divmod(ticks,100)
        return f"{h}:{m:02}:{s:02}.{ticks:02}"
    size=max(24,round(min(w,h)*q["size"]/1080))
    margin=round(h*(100-q["position"])/100); side=round(w*.07)
    measure=ImageFont.truetype(str(chosen),size=size).getlength
    primary=ass_color(q["text_color"]); box=ass_color("#10151C",round(255*(100-q["background_opacity"])/100))
    border=3 if q["background"] else 1
    outline=box if q["background"] else "&H00101010"
    stroke=round(size*.15) if q["background"] else max(2,round(size*.055))
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{family},{size},{primary},{primary},{outline},&H00000000,-1,0,0,0,100,100,0,0,{border},{stroke},0,2,{side},{side},{margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines=[];total_words=0
    def event(a,b,t):
        if ass_time(a)==ass_time(b): return
        lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Default,,0,0,0,,{t}")
    for a,b,t in rows:
        layout=balanced_lines(t,measure,(w-2*side)*.94)
        if len(layout)*size*1.5>h*.35:
            raise ValueError("字幕過長，請拆成短句或調小字級")
        if q["animation"]=="word" and words:
            active=timed_highlights(t,[x for x in words if float(x["end"])>a and float(x["start"])<b],a,b)
            previous=a
            for x,y,i,j in active:
                if x>previous: event(previous,x,decorate(layout,q))
                event(x,y,decorate(layout,q,(i,j)));previous=y;total_words+=1
            if previous<b: event(previous,b,decorate(layout,q))
        else:
            prefix=r"{\fad(100,100)}" if q["animation"]=="fade" and b-a>.35 else ""
            event(a,b,prefix+decorate(layout,q))
    if stats is not None: stats.update(word_events=total_words,animation=q["animation"],cue_count=len(rows))
    if q["animation"]=="word" and not total_words: raise ValueError("逐詞字幕缺少有效 Whisper 時間戳；請重新辨識或選擇淡入樣式")
    temp=out.with_name(out.stem+".tmp.mp4")
    try:
        with tempfile.TemporaryDirectory(prefix="mpt-burn-") as d:
            d=Path(d);(d/"fonts").mkdir()
            shutil.copyfile(chosen,d/"fonts"/chosen.name)
            (d/"captions.ass").write_text(header+"\n".join(lines)+"\n",encoding="utf-8")
            cmd=[get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-y","-i",str(video),"-vf","ass=captions.ass:fontsdir=fonts","-map","0:v:0","-map","0:a:0?","-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(temp)]
            result=subprocess.run(cmd,cwd=d,capture_output=True,timeout=600)
            if result.returncode: raise RuntimeError(result.stderr.decode("utf-8",errors="replace")[-1000:])
        validate_decode(temp,out.with_suffix(".decode.log"))
        with VideoFileClip(str(temp)) as clip:
            if (clip.w,clip.h)!=(w,h) or abs(clip.duration-duration)>.15 or (clip.audio is not None)!=audio: raise RuntimeError("Burned output dimensions, duration or audio mismatch")
        # Confirm actual visible pixel changes in the caption zone during a cue.
        import numpy as np
        a,b,_=max(rows,key=lambda x:x[1]-x[0])
        midpoint=(a+b)/2
        def frame(p):
            raw=subprocess.check_output([get_ffmpeg_exe(),"-v","error","-ss",str(midpoint),"-i",str(p),"-frames:v","1","-vf",f"crop={w}:{h//2}:0:{max(0,min(h-h//2,round(h*q['position']/100)-h//2))},format=gray","-f","rawvideo","-"],timeout=30)
            return np.frombuffer(raw,dtype=np.uint8).astype(np.int16)
        before,after=frame(video),frame(temp)
        if before.size!=after.size or np.count_nonzero(np.abs(before-after)>40)<100: raise RuntimeError("Caption-zone pixel change check failed")
        temp.replace(out)
    finally: temp.unlink(missing_ok=True)
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("video");p.add_argument("srt");p.add_argument("output")
    p.add_argument("--style",type=Path,help="Optional local subtitle style JSON")
    p.add_argument("--words",type=Path,help="Actual Whisper word timestamps, for word animation")
    a=p.parse_args()
    import json
    style=json.loads(a.style.read_text(encoding="utf-8-sig")) if a.style else None
    words=json.loads(a.words.read_text(encoding="utf-8-sig")) if a.words else None
    stats={}
    output=burn_subtitles(a.video,a.srt,a.output,style=style,words=words,stats=stats)
    print("PASS: burned subtitle render, decode and caption-zone pixel check:",output,json.dumps(stats,ensure_ascii=False))
