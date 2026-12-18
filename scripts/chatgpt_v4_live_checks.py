"""Live acceptance on the user's PC; no credentials or private media in report."""
import json, time, tempfile, shutil
from pathlib import Path
from uuid import uuid4
from chatgpt_stage4_job import BASE
from chatgpt_v4_voice_readiness import readiness
from chatgpt_v4_commons import search_images,download_image
from chatgpt_v4_storyboard import storyboard,local_models,VISION_MODELS,visual_review
from chatgpt_v4_scene_render import render_scenes

def main():
    root=BASE/"v4-live-acceptance"/uuid4().hex;root.mkdir(parents=True)
    reports={}
    def check(name,fn):
        try: result=fn();reports[name]={"status":"passed","result":result}
        except Exception as e: reports[name]={"status":"failed","reason":str(e)[:400]}
        print(name+" "+json.dumps(reports[name],ensure_ascii=False),flush=True)
        (root/"report.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding="utf-8")
    check("HARDWARE",lambda:readiness(BASE))
    assets=[]
    def commons():
        for query in ("industrial roller shutter","modern architecture"):
            rows=search_images(query)
            for row in rows:
                # Only public domain, CC0 or attribution-only licenses in automatic test.
                # Keep attribution with the downloaded example. Never claim company product.
                if row["license"] not in ("Public domain","CC0","CC BY 4.0","CC BY 3.0","CC BY 2.0"): continue
                try: data=download_image(row)
                except Exception: continue
                path=root/("commons-"+str(len(assets)+1)+".jpg");path.write_bytes(data)
                assets.append(path)
                (path.with_suffix(".json")).write_text(json.dumps({k:v for k,v in row.items() if k!="url"},ensure_ascii=False,indent=2),encoding="utf-8")
                break
        if not assets: raise RuntimeError("No eligible image downloaded; use manual local media")
        return {"downloads":len(assets),"files":[str(x) for x in assets],"visual_review":"pending"}
    check("COMMONS_LIVE",commons)
    scenes=[]
    def plan():
        scenes.extend(storyboard("建築安全，從專業設計開始。重視製作工藝，讓品質與安全同行。",15,use_ai=True))
        return {"method":"live local Ollama","scenes":scenes}
    check("OLLAMA_STORYBOARD",plan)
    def vision():
        models=local_models(VISION_MODELS)
        if not models or not assets: raise RuntimeError("Installed vision model and test photo required")
        return visual_review(assets[0],models[0],"防火捲門")
    check("VISION_INFERENCE",vision)
    def render():
        if not scenes or not assets: raise RuntimeError("Live storyboard and Commons downloads required")
        # A technical preview only, not a corporate product film. User still reviews relevance.
        path,report=render_scenes(scenes,[(assets[i%len(assets)].name,assets[i%len(assets)].read_bytes()) for i in range(len(scenes))],approved=True,root=root/"renders")
        return report
    check("SCENE_RENDER",render)
    def asr():
        from chatgpt_v4_subtitles import transcribe_local
        from difflib import SequenceMatcher
        import re
        model=BASE/"optional-ai"/"whisper-base"
        # Only the known non-private maintenance fixture, never arbitrary production recordings.
        candidates=[]
        for manifest in (BASE/"v4-maintenance-acceptance").glob("*/job.json"):
            try:
                data=json.loads(manifest.read_text(encoding="utf-8"))
                if data.get("status")=="passed" and data.get("settings",{}).get("script")=="這是影片接合測試，確認配音與字幕正常。":
                    candidates.extend(manifest.parent.glob("storage/tasks/*/audio.mp3"))
            except (ValueError,OSError): pass
        if not candidates: raise RuntimeError("Known test speech fixture missing; use a recording in Advanced Studio")
        start=time.monotonic()
        srt,rows=transcribe_local(candidates[-1],model)
        (root/"recognized.srt").write_text(srt,encoding="utf-8")
        normalize=lambda t:re.sub(r"[^\w\u3400-\u9fff]","",t)
        actual="".join(x["text"] for x in rows)
        expected="這是影片接合測試，確認配音與字幕正常。"
        score=SequenceMatcher(None,normalize(actual),normalize(expected)).ratio()
        if score<.7: raise RuntimeError("Speech transcript similarity below 0.70: "+str(round(score,3)))
        return {"source":"existing synthetic TTS maintenance speech, not personal recording","similarity":round(score,3),"seconds":round(time.monotonic()-start,2),"transcript":actual,"srt":str(root/"recognized.srt")}
    check("WHISPER_LIVE",asr)
    def voice_status():
        import socket
        from chatgpt_v4_voice_profile import profiles
        with socket.create_connection(("127.0.0.1",9880),timeout=2): pass
        return {"scope":"loopback TCP port only, not speech inference","reference_profiles":len(profiles(BASE))}
    check("VOICE_PORT_ONLY",voice_status)
    print("REPORT "+str(root/"report.json"),flush=True)
if __name__=="__main__":main()
