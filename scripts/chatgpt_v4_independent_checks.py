"""Independent remaining live checks; reuse installed models, no downloads of models."""
import json
from pathlib import Path
from uuid import uuid4
from PIL import Image, ImageDraw
from chatgpt_stage4_job import BASE
from chatgpt_v4_storyboard import storyboard, local_models, VISION_MODELS, visual_review
from chatgpt_v4_commons import search_images, download_image, CommonsDeferred
from chatgpt_v4_scene_render import render_scenes

def main(commons_only=False):
    root=BASE/"v4-independent-checks"/uuid4().hex
    root.mkdir(parents=True)
    results={}
    def record(name,status,**data):
        results[name]={"status":status,**data}
        print(name+" "+json.dumps(results[name],ensure_ascii=False),flush=True)
        (root/"report.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")

    # Technical fixtures are deliberately synthetic and never count as external downloads.
    shutter=root/"synthetic-shutter.png"
    im=Image.new("RGB",(960,640),"#d8d8d8"); d=ImageDraw.Draw(im)
    d.rectangle((80,55,880,580),fill="#b1b5b9",outline="#323638",width=12)
    d.rectangle((65,42,895,110),fill="#535b60")
    for y in range(125,565,27): d.line((100,y,860,y),fill="#62696d",width=4)
    d.rectangle((80,110,104,580),fill="#41464a");d.rectangle((856,110,880,580),fill="#41464a")
    im.save(shutter)
    other=root/"synthetic-landscape.png"
    im=Image.new("RGB",(960,640),"#91c8e4");d=ImageDraw.Draw(im)
    d.polygon([(0,500),(220,120),(450,500),(730,180),(960,500)],fill="#65835d")
    d.rectangle((0,500,960,640),fill="#4d7045");im.save(other)

    # Commons tested independently; CC BY-SA previews not automatically incorporated in films.
    attempts=[];asset=None;deferred=False
    for query in ("industrial roller shutter","rolling shutter","modern architecture"):
        stat={"query":query,"download_errors":[]}
        attempts.append(stat)
        try:
            rows=search_images(query,diagnostics=stat)
            for row in rows[:5]:
                try:
                    data=download_image(row)
                    asset=root/"commons-preview.jpg";asset.write_bytes(data)
                    credit={k:v for k,v in row.items() if k!="url"}
                    (root/"commons-credit.json").write_text(json.dumps(credit,ensure_ascii=False,indent=2),encoding="utf-8")
                    break
                except CommonsDeferred as e:
                    stat["deferred"]=str(e);deferred=True;break
                except Exception as e: stat["download_errors"].append(str(e)[:200])
        except CommonsDeferred as e:
            stat["deferred"]=str(e);deferred=True
        except Exception as e: stat["error"]=str(e)[:200]
        if asset or deferred: break
    record("COMMONS_LIVE","passed" if asset else ("deferred" if deferred else "failed"),attempts=attempts,preview=str(asset) if asset else None,scope="standalone licensed image preview; relevance and license obligations require review")

    if commons_only:
        print("REPORT "+str(root/"report.json"),flush=True)
        return

    try:
        models=local_models(VISION_MODELS)
        if not models: raise RuntimeError("No allowlisted local vision model found")
        model="qwen2.5vl:7b" if "qwen2.5vl:7b" in models else models[0]
        a=visual_review(shutter,model,"防火捲門")
        b=visual_review(other,model,"防火捲門")
        record("VISION_INFERENCE","passed",model=model,shutter=a,unrelated=b,scope="actual local inference on synthetic fixtures")
        record("VISION_DISCRIMINATION","passed" if a["score"]>b["score"] else "failed",shutter_score=a["score"],unrelated_score=b["score"],scope="single synthetic pair, not a calibrated accuracy benchmark")
    except Exception as e: record("VISION_INFERENCE","failed",reason=str(e)[:400])
    if asset:
        try:
            models=local_models(VISION_MODELS)
            model="qwen2.5vl:7b" if "qwen2.5vl:7b" in models else models[0]
            record("VISION_PUBLIC_IMAGE","passed",result=visual_review(asset,model,"防火捲門"),scope="one public image; relevance requires manual review")
        except Exception as e: record("VISION_PUBLIC_IMAGE","failed",reason=str(e)[:400])

    try:
        # Reuse a successful previous live plan if present; otherwise call local model again.
        scenes=None
        for p in sorted((BASE/"v4-live-acceptance").glob("*/report.json"),key=lambda p:p.stat().st_mtime,reverse=True):
            try:
                item=json.loads(p.read_text(encoding="utf-8"))["OLLAMA_STORYBOARD"]
                if item["status"]=="passed" and item["result"]["method"]=="live local Ollama":
                    scenes=item["result"]["scenes"];break
            except (OSError,ValueError,KeyError,TypeError): continue
        if scenes is None:
            scenes=storyboard("建築安全，從專業設計開始。重視製作工藝，讓品質與安全同行。",15,use_ai=True)
        files=[shutter,other]
        out,report=render_scenes(scenes,[(files[i%2].name,files[i%2].read_bytes()) for i in range(len(scenes))],approved=True,root=root/"render")
        record("SCENE_RENDER","passed",result=report,scope="technical render from AI plan and synthetic media; no public or company asset identity claimed")
    except Exception as e: record("SCENE_RENDER","failed",reason=str(e)[:400])
    print("REPORT "+str(root/"report.json"),flush=True)
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--commons-only",action="store_true",help="Do not repeat previously passed vision or render tests")
    main(parser.parse_args().commons_only)
