"""Only new integrated acceptance; reuse prior known fixtures and installed models."""
import argparse,json,tempfile
from pathlib import Path
from unittest.mock import patch
from chatgpt_stage4_job import BASE
from chatgpt_v4_integrated import run_integrated,timed_plan,probe_nvenc
from chatgpt_v4_commons import CommonsDeferred,search_images
from chatgpt_v4_independent_checks import main as commons_check

SCRIPT="這是影片接合測試，確認配音與字幕正常。"

def fixture_audio():
    for p in sorted((BASE/"v4-maintenance-acceptance").glob("*/job.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            obj=json.loads(p.read_text(encoding="utf-8"))
            if obj.get("status")=="passed" and obj.get("settings",{}).get("script")==SCRIPT:
                files=list(p.parent.glob("storage/tasks/*/audio.mp3"))
                if files: return files[0]
        except (OSError,ValueError,KeyError,TypeError): continue
    raise RuntimeError("Known public synthetic TTS test audio missing; use your approved recording in the integrated UI")

def fixture_images():
    for p in sorted((BASE/"v4-independent-checks").glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            obj=json.loads(p.read_text(encoding="utf-8"))
            if obj.get("VISION_DISCRIMINATION",{}).get("status")=="passed":
                files=[p.parent/"synthetic-shutter.png",p.parent/"synthetic-landscape.png"]
                if all(x.is_file() for x in files): return files
        except (OSError,ValueError,KeyError,TypeError): continue
    raise RuntimeError("Prior synthetic image fixtures missing; use approved real media in UI")

def cooldown_test():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"cooldown.json"
        with patch("chatgpt_v4_commons.cooldown_path",return_value=path),patch("chatgpt_v4_commons.requests.get") as get:
            res=get.return_value.__enter__.return_value
            res.status_code=429;res.headers={"Retry-After":"120"}
            for i in range(2):
                try: search_images("rolling shutter")
                except CommonsDeferred: pass
                else: raise AssertionError("Expected deferred")
            assert get.call_count==1 and path.is_file()
    return {"status":"passed","scope":"mock 429 and persistent cooldown; no real network request"}

def main():
    p=argparse.ArgumentParser();p.add_argument("--commons-live",action="store_true");a=p.parse_args()
    print("COMMONS_COOLDOWN "+json.dumps(cooldown_test()),flush=True)
    plan=timed_plan([{"start":.1,"end":1.1,"text":"一"},{"start":1.6,"end":3.1,"text":"二"}],3.2)
    assert plan[0]["end"]==2 and plan[-1]["kind"]=="outro" and len(plan)==4
    print("PASS: new speech-timed plan with brand offsets",flush=True)
    try:
        voice=fixture_audio();images=fixture_images()
        final,report=run_integrated(SCRIPT,"防火捲門",[(x.name,x.read_bytes()) for x in images],narration=(voice.name,voice.read_bytes()),benchmark=True,approved=True,root=BASE/"v4-integrated-acceptance")
        assert report["steps"]["vision"]["selected_indices"]==[0], "Unexpected fixture selection"
        print("INTEGRATED_LIVE "+json.dumps({"status":"passed","scope":"real local ASR, Qwen classification, vision and branded render with reused synthetic fixtures; not user's voice or real product","report":report},ensure_ascii=False),flush=True)
    except Exception as e:
        print("INTEGRATED_LIVE "+json.dumps({"status":"failed","reason":str(e)[:400]},ensure_ascii=False),flush=True)
        print("NVENC_PROBE "+json.dumps(probe_nvenc(),ensure_ascii=False),flush=True)
    if a.commons_live: commons_check(commons_only=True)
    print("Review each result. User voice synthesis, real media quality and subtitle review remain independent.",flush=True)

if __name__=="__main__":main()
