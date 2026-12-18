"""New subtitle/vision cache/encoder benchmark checks only. Existing model installs are reused."""
import argparse,json,math,subprocess,tempfile,time
from pathlib import Path
from uuid import uuid4
from PIL import ImageFont
from imageio_ffmpeg import get_ffmpeg_exe
from filelock import FileLock
from chatgpt_stage4_job import BASE,HISTORY
from chatgpt_v4_integrated_acceptance import fixture_audio,fixture_images,SCRIPT
from chatgpt_v4_audio import inspect_audio
from chatgpt_v4_integrated import run_integrated
from chatgpt_v4_caption_style import balanced_lines,timed_highlights,split_timed_cues,settings
from chatgpt_v4_encoder_choice import cohort,choose,record
from chatgpt_v4_vision_cache import model_digest,cached_review
from chatgpt_v4_storyboard import visual_review
from chatgpt_v4_burn_subtitles import burn_subtitles

def baseline():
    text="這是影片結合測試，確認配音與字幕正常。"
    # Fixed-width fixture for deterministic wrapping logic, actual font checked by rendering below.
    lines=balanced_lines(text,len,14)
    assert "".join(lines)==text and all(len(x.rstrip("。，"))>1 for x in lines)
    assert timed_highlights("確認字幕",[{"start":2.1,"end":2.6,"text":"確認"},{"start":2.6,"end":3,"text":"字幕"}],2,3)==[(2.1,2.6,0,2),(2.6,3,2,4)]
    with tempfile.TemporaryDirectory() as d:
        k=cohort("9:16",15,3,1)
        assert choose(d,k,True,"auto")[0]=="libx264"
        for _ in range(2): record(d,k,{"encoder":"libx264","wall_seconds":2},{"encoder":"h264_nvenc","wall_seconds":1})
        assert choose(d,k,True,"auto")[0]=="h264_nvenc"
        assert choose(d,k,False,"auto")[0]=="libx264"
    return {"status":"passed","lines":lines,"scope":"layout and timing fixtures; encoder policy fixture, not real performance"}

def run():
    p=argparse.ArgumentParser()
    p.add_argument("--bench",action="store_true")
    p.add_argument("--trials",type=int,choices=[1,2],default=2)
    a=p.parse_args()
    root=BASE/"v4-pro-quality-acceptance"/uuid4().hex;root.mkdir(parents=True)
    report={}
    def emit(name,value):
        report[name]=value
        print(name+" "+json.dumps(value,ensure_ascii=False),flush=True)
        (root/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    emit("CAPTION_POLICY",baseline())
    # The most recent original integrated fixture is a known non-private sample only.
    try:
        candidates=[]
        for meta in (BASE/"v4-integrated-acceptance").glob("*/integrated-report.json"):
            data=json.loads(meta.read_text(encoding="utf-8"))
            if data.get("status")=="passed" and (meta.parent/"narration.srt").is_file():
                v=Path(data.get("soft_subtitle_file") or data["file"])
                if not data.get("soft_subtitle_file") and "burned" in data.get("subtitle",""): continue
                if v.is_file() and v.resolve().is_relative_to(meta.parent.resolve()):
                    candidates.append((meta.stat().st_mtime,v,meta.parent/"narration.srt"))
        _,v,srt=max(candidates,key=lambda x:x[0])
        start=time.monotonic()
        out=burn_subtitles(v,srt,root/"caption-quality.mp4")
        emit("CAPTION_RENDER",{"status":"passed","seconds":round(time.monotonic()-start,3),"file":str(out),"scope":"actual styled hard caption and decode; manual glyph review required"})
    except Exception as e: emit("CAPTION_RENDER",{"status":"failed","reason":str(e)[:400]})
    try:
        img=fixture_images()[0];model="qwen2.5vl:7b";digest=model_digest(model)
        if not digest: raise RuntimeError("Model digest unavailable")
        with tempfile.TemporaryDirectory() as d:
            t=time.monotonic();first,hit1=cached_review(img,model,"防火捲門",d,visual_review,digest);cold=time.monotonic()-t
            t=time.monotonic();second,hit2=cached_review(img,model,"防火捲門",d,visual_review,digest);warm=time.monotonic()-t
            assert not hit1 and hit2 and first==second
        emit("VISION_CACHE_LIVE",{"status":"passed","cold_seconds":round(cold,4),"warm_seconds":round(warm,4),"identical_result":True,"scope":"single actual local model inference plus isolated cache hit"})
    except Exception as e: emit("VISION_CACHE_LIVE",{"status":"failed","reason":str(e)[:400]})
    if a.bench:
        try:
            voice=fixture_audio();assets=[(x.name,x.read_bytes()) for x in fixture_images()]
            length=inspect_audio(voice,max_seconds=56)["seconds"]
            for total in (15,30,60):
                target=total-4
                repeats=max(1,math.floor(target/length))
                if repeats*length>target+.001: raise RuntimeError("Known fixture is longer than target")
                wav=root/f"benchmark-{total}.wav"
                subprocess.run([get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-y","-stream_loop",str(repeats-1),"-i",str(voice),"-vn","-af","apad","-t",str(target),"-ar","24000","-ac","1","-c:a","pcm_s16le",str(wav)],check=True,timeout=60)
                for trial in range(1,a.trials+1):
                    label=f"FULL_{total}S_TRIAL_{trial}"
                    try:
                        out,data=run_integrated(SCRIPT*repeats,"防火捲門",assets,narration=(wav.name,wav.read_bytes()),caption_style={"animation":"word"},encoder_mode="auto",benchmark=True,approved=True,root=root/"benchmarks")
                        if abs(data["plan"][-1]["end"]-total)>.05 or data["steps"]["burned_subtitles"]["word_events"]<1: raise RuntimeError("Duration or actual word highlighting mismatch")
                        emit(label,{"status":"passed","file":str(out),"target_seconds":total,"wall_seconds":data["wall_seconds"],"asr":data["steps"]["asr"],"vision":data["steps"]["vision"],"encoder":data["steps"]["encoder_choice"],"encoder_comparison":data["steps"].get("encoder_comparison"),"burned_subtitles":data["steps"]["burned_subtitles"],"scope":"repeated synthetic TTS and synthetic images; both scene encoders compared, only selected output gets final hard captions; not real product quality"})
                    except Exception as e: emit(label,{"status":"failed","reason":str(e)[:400]})
        except Exception as e: emit("BENCHMARK_SETUP",{"status":"failed","reason":str(e)[:400]})
    print("REPORT "+str(root/"report.json"),flush=True)
if __name__=="__main__":
    HISTORY.mkdir(parents=True,exist_ok=True)
    with FileLock(str(HISTORY/".render.lock"),timeout=0): run()
