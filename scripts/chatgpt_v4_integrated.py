"""Approved local end-to-end enterprise video: actual ASR timing, vision screening,
brand intro/outro, local audio, optional NVENC and soft subtitles. No cloud calls.
"""
import json, math, subprocess, time, re
from difflib import SequenceMatcher
from pathlib import Path
from uuid import uuid4
from imageio_ffmpeg import get_ffmpeg_exe
from chatgpt_stage4_job import BASE, EXTS, MAX_BYTES, MUSIC, parse_job, brand_card
from chatgpt_v4_audio import inspect_audio
from chatgpt_v4_subtitles import transcribe_local,srt_text,mux_subtitles
from chatgpt_v4_storyboard import visual_review,local_models,VISION_MODELS,generate_json,INTENTS
from chatgpt_stage3_sources import LOCAL_MODEL
from chatgpt_v4_options import classify_rows, apply_script, choose_encoder, word_groups
from chatgpt_stage4_ai import profile
from chatgpt_v4_scene_render import render_scenes
from chatgpt_v4_intro import animate_intro
from chatgpt_v4_voice_profile import synthesize

TOPICS={"防火捲門":"fire","防水閘門":"flood","建築防護":"technology","企業形象":"technology","工程實績":"technology"}

def timed_plan(rows,duration):
    """Use actual ASR segments, not guessed speech lengths. Group to <=6 content shots."""
    if not math.isfinite(duration) or not 1<=duration<=56: raise ValueError("旁白限 1–56 秒（含品牌片頭尾後最多60秒）")
    spans=[]
    for row in rows:
        a,b=float(row["start"]),float(row["end"]);t=str(row["text"]).strip()
        if not math.isfinite(a) or not math.isfinite(b): raise ValueError("Invalid ASR time")
        a=max(0,min(duration,a));b=max(0,min(duration,b))
        if t and b>a: spans.append({"start":a,"end":b,"text":t})
    spans.sort(key=lambda x:x["start"])
    if not spans: raise ValueError("語音辨識無有效文字")
    while len(spans)>6:
        i=min(range(len(spans)-1),key=lambda i:spans[i+1]["end"]-spans[i]["start"])
        spans[i:i+2]=[{"start":spans[i]["start"],"end":max(spans[i]["end"],spans[i+1]["end"]),"text":spans[i]["text"]+spans[i+1]["text"]}]
    # Snap to frames. Merge tiny shots instead of creating zero-frame intervals.
    total=math.ceil(duration*24)
    starts=[0];texts=[spans[0]["text"]]
    for span in spans[1:]:
        n=round(span["start"]*24)
        if n-starts[-1]<12 or total-n<12:
            texts[-1]+=span["text"]
        else:
            starts.append(n);texts.append(span["text"])
    ends=starts[1:]+[total]
    plan=[{"scene":1,"start":0,"end":2,"text":"品牌片頭","kind":"intro"}]
    for a,b,t in zip(starts,ends,texts):
        plan.append({"scene":len(plan)+1,"start":2+a/24,"end":2+b/24,"text":t,"kind":"content"})
    end=plan[-1]["end"]
    plan.append({"scene":len(plan)+1,"start":end,"end":end+2,"text":"品牌片尾","kind":"outro"})
    return plan

def classify_plan(plan):
    rows=[{"scene":s["scene"],"text":s["text"]} for s in plan if s["kind"]=="content"]
    prompt="按旁白分鏡分類，只輸出 JSON {\"scenes\":[{\"scene\":2,\"intent\":\"product\"}]}。保留所有 scene 編號，intent 限 product, manufacture, installation, architecture, closing。不可改寫旁白。"+json.dumps(rows,ensure_ascii=False)
    result=generate_json(LOCAL_MODEL,prompt)
    def predict(text):
        return generate_json(LOCAL_MODEL,'將以下旁白分類。只回傳 JSON {"intent":"product"}，intent 限 product, manufacture, installation, architecture, closing。旁白：'+text)
    mapping=classify_rows(rows,result,predict,INTENTS)
    for s in plan:
        if s["kind"]=="content":
            s["intent"]="product" if profile(s["text"])!="general" else mapping[s["scene"]]
    return plan

def probe_nvenc():
    cmd=[get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-f","lavfi","-i","color=black:s=1080x1920:r=24","-frames:v","4","-c:v","h264_nvenc","-preset","p4","-rc","vbr","-cq","20","-b:v","0","-f","null","-"]
    try:
        p=subprocess.run(cmd,capture_output=True,timeout=30)
        return {"status":"passed" if p.returncode==0 else "unavailable","reason":p.stderr.decode("utf-8",errors="replace")[-600:]}
    except (OSError,subprocess.TimeoutExpired) as e: return {"status":"unavailable","reason":str(e)}

def screen_assets(assets,model,topic,root):
    if model not in local_models(VISION_MODELS): raise ValueError("本機視覺模型未就緒")
    if not 1<=len(assets)<=8 or sum(len(data) for _,data in assets)>MAX_BYTES: raise ValueError("素材限1–8份，合計150 MiB")
    from chatgpt_v4_vision_cache import cached_review,model_digest
    digest=model_digest(model)
    ranked=[];reports=[]
    for i,(name,data) in enumerate(assets):
        ext=Path(name).suffix.lower()
        if ext not in EXTS or not data or len(data)>45*1024*1024: raise ValueError("每份辨識素材上限45 MiB，格式需支援")
        p=root/f"candidate-{i}{ext}";p.write_bytes(data)
        try:
            result,cache_hit=cached_review(p,model,topic,BASE,visual_review,digest)
        except Exception as e:
            reports.append({"asset_index":i,"name":Path(name).name,"eligible":False,"reason":str(e)[:300]});continue
        frames=result["frames"]
        minimum=70 if topic=="建築防護" else 80
        # All sampled frames must clear threshold and express no uncertainty.
        eligible=bool(frames) and all(x["score"]>=minimum and not x["uncertain"] for x in frames)
        reports.append({"asset_index":i,"name":Path(name).name,"eligible":eligible,"result":result,"cache_hit":cache_hit})
        if eligible: ranked.append((result["score"],i))
    ranked.sort(key=lambda x:(-x[0],x[1]))
    return [i for _,i in ranked],reports

def run_integrated(script,topic,assets,*,narration=None,profile_id=None,model="qwen2.5vl:7b",aspect="9:16",prefer_gpu=True,benchmark=False,approved=False,root=None,caption_style=None,encoder_mode=None,cinematic=False,word_limit=12,use_script=False,director=None):
    from chatgpt_v4_caption_style import settings,split_timed_cues
    from chatgpt_v4_encoder_choice import cohort,choose,record
    caption=settings(caption_style)
    mode=encoder_mode or ("gpu" if prefer_gpu else "cpu")
    if approved is not True: raise ValueError("確認本人聲音及所有素材使用權後才能製作")
    if topic not in TOPICS: raise ValueError("主題不正確")
    if bool(narration)==bool(profile_id): raise ValueError("選擇本人錄音或私人聲音設定其中一種")
    q=parse_job(json.dumps({"script":script,"aspect":aspect,"brand":"sy","brand_style":TOPICS[topic],"brand_visual":"animated","brand_outro":True,"title":topic},ensure_ascii=False))
    start=time.monotonic()
    job=Path(root or BASE/"integrated-renders")/uuid4().hex;job.mkdir(parents=True)
    report={"status":"running","scope":"local integrated render; manual review of identity, speech and visual quality required","steps":{}}
    from chatgpt_v4_library import atomic_json
    atomic_json(job/"task.json",dict(topic=topic,script=script,aspect=aspect,caption_style=caption,encoder_mode=mode))
    def save():
        atomic_json(job/"integrated-report.json",report)
    save()
    try:
        if profile_id:
            audio,info=synthesize(BASE,profile_id,script,consent=True)
            narration=("own-ai-voice.wav",audio)
        name,data=narration
        ext=Path(name).suffix.lower()
        if ext not in MUSIC or not 0<len(data)<=25*1024*1024: raise ValueError("旁白音檔不正確")
        voice=job/("voice"+ext);voice.write_bytes(data)
        info=inspect_audio(voice,max_seconds=56)
        report["steps"]["voice"]={"source":"consented_reference_synthesis" if profile_id else "user_recording","seconds":info["seconds"]}
        save()
        t=time.monotonic()
        _,rows=transcribe_local(voice,BASE/"optional-ai"/"whisper-base",word_timestamps=True)
        if director: director.transcript(rows)
        normalize=lambda s: re.sub(r"[^\w\u3400-\u9fff]","",s)
        actual="".join(str(x["text"]) for x in rows)
        similarity=SequenceMatcher(None,normalize(script),normalize(actual)).ratio()
        report["steps"]["script_check"]={"similarity":round(similarity,3),"threshold":.65,"scope":"ASR text similarity, not calibrated word accuracy"}
        save()
        if similarity<.65: raise ValueError("辨識旁白與影片文案差異過大，請核對音檔及文案")
        plan=timed_plan(rows,info["seconds"])
        groups=word_groups(rows,word_limit) if caption["animation"]=="word" else []
        if groups and groups[-1]["end"]>info["seconds"]+.001:
            groups=[]
        matched=bool(groups and use_script and apply_script(groups,script))
        if director and groups:
            matched=director.align(groups,script,matched)
        if groups:
            (job/"words.json").write_text(json.dumps(groups,ensure_ascii=False,indent=2),encoding="utf-8")
        report["steps"]["captions"]={"word_groups":len(groups),"script_text":matched,
                                      "fallback":caption["animation"]=="word" and not groups}
        caption_rows=groups or split_timed_cues(rows,info["seconds"])
        offset=[{"start":max(0,float(x["start"]))+2,"end":min(info["seconds"],float(x["end"]))+2,"text":x["text"]} for x in caption_rows]
        words=[{"start":float(w["start"])+2,"end":float(w["end"])+2,"text":w["text"]} for row in rows for w in row.get("words",[])]
        if director and groups:
            words=[dict(text=w["text"],start=w["start"]+2,end=w["end"]+2) for g in groups for w in g["words"]]
        if words: (job/"word-timestamps.json").write_text(json.dumps(words,ensure_ascii=False),encoding="utf-8")
        sub=job/"narration.srt";sub.write_text(srt_text(offset,plan[-2]["end"]),encoding="utf-8")
        report["steps"]["asr"]={"seconds":round(time.monotonic()-t,3),"subtitle_offset":2,"segments":len(rows),"word_timestamps":len(words),"caption_cues":len(caption_rows),"timeline_source":"actual ASR segments; not word-level forced alignment"}
        report["plan"]=plan;save()
        t=time.monotonic()
        classify_plan(plan)
        if director: director.release(LOCAL_MODEL)
        report["steps"]["storyboard"]={"seconds":round(time.monotonic()-t,3),"method":"local Ollama classification with ASR time boundaries"}
        save()
        t=time.monotonic()
        eligible,reviews=screen_assets(assets,model,topic,job)
        report["steps"]["vision"]={"seconds":round(time.monotonic()-t,3),"reviews":reviews,"selected_indices":eligible,"cache_hits":sum(x.get("cache_hit",False) for x in reviews),"scope":"topic-level sampled-frame heuristic; not per-sentence semantic match or certification"}
        save()
        if not eligible: raise ValueError("沒有素材通過視覺篩選；請增加相關實拍素材，不自動放寬門檻")
        intro=job/"intro.png";intro.write_bytes(brand_card(q)[1])
        intro_video=animate_intro(intro,q)
        content_count=len(plan)-2
        ordered=[(intro_video.name,intro_video.read_bytes())]+[assets[eligible[i%len(eligible)]] for i in range(content_count)]+[brand_card(q,outro=True)]
        report["steps"]["asset_order"]={"content_indices":[eligible[i%len(eligible)] for i in range(content_count)],"repeated_if_needed":True,"scope":"topic-level ranking and sequential allocation; scene labels are advisory, not exact per-scene visual matching"}
        if director:
            ordered[1:-1],report["steps"]["asset_order"]=director.arrange(plan,assets,eligible,reviews,job)
        probe=probe_nvenc() if mode!="cpu" or benchmark else {"status":"not_requested"}
        report["steps"]["nvenc_probe"]=probe;save()
        options=dict(approved=True,root=job/"renders",narration_delay=2,cinematic=cinematic)
        key=cohort(aspect,plan[-1]["end"],len(plan),sum(Path(name).suffix.lower() not in (".png",".jpg",".jpeg",".webp") for name,_ in ordered))
        if cinematic:
            key+=":motion1"
        encoder,reason=choose(BASE,key,probe["status"]=="passed",mode)
        if mode=="auto" and encoder=="h264_nvenc":
            guarded,detail=choose_encoder(True,plan[-1]["end"],True)
            if guarded!=encoder:
                encoder,reason=guarded,detail
        report["steps"]["encoder_choice"]={"mode":mode,"cohort":key,"encoder":encoder,"reason":reason}
        try:
            raw,metrics=render_scenes(plan,ordered,aspect,narration,encoder=encoder,**options)
        except Exception as e:
            if encoder!="h264_nvenc": raise
            report["steps"]["gpu_fallback"]=str(e)[:300];save()
            raw,metrics=render_scenes(plan,ordered,aspect,narration,encoder="libx264",**options)
        report["steps"]["render"]=metrics;save()
        if benchmark and probe["status"]=="passed":
            other="libx264" if metrics["encoder"]=="h264_nvenc" else "h264_nvenc"
            try:
                compare,other_metrics=render_scenes(plan,ordered,aspect,narration,encoder=other,**options)
                record(BASE,key,metrics,other_metrics)
                report["steps"]["encoder_comparison"]={"selected":metrics["encoder"],"selected_seconds":metrics["wall_seconds"],"selected_bytes":raw.stat().st_size,"comparison":other,"comparison_seconds":other_metrics["wall_seconds"],"comparison_bytes":compare.stat().st_size,"scope":"same inputs, single trial; encoders differ in quality settings, not objective image-quality equivalence"}
            except Exception as e: report["steps"]["encoder_comparison"]={"status":"failed","reason":str(e)[:300]}
        if director:
            raw=director.finish(raw,plan,job)
        soft=mux_subtitles(raw,sub,job/"final-enterprise-soft.mp4")
        check=subprocess.check_output([get_ffmpeg_exe(),"-v","error","-i",str(soft),"-map","0:s:0","-f","srt","-"],timeout=60).decode("utf-8",errors="strict")
        expected=re.findall(r"(\d\d:\d\d:\d\d,\d{3}) --> (\d\d:\d\d:\d\d,\d{3})",sub.read_text(encoding="utf-8"))
        actual_times=re.findall(r"(\d\d:\d\d:\d\d,\d{3}) --> (\d\d:\d\d:\d\d,\d{3})",check)
        if expected!=actual_times or not actual_times: raise RuntimeError("輸出字幕時間軸與SRT不符")
        from chatgpt_v4_burn_subtitles import burn_subtitles
        t=time.monotonic()
        subtitle_stats={}
        final=burn_subtitles(soft,sub,job/"final-enterprise.mp4",style=caption,words=words,stats=subtitle_stats)
        report["steps"]["burned_subtitles"]={"status":"passed","seconds":round(time.monotonic()-t,3),**subtitle_stats,"scope":"decode and caption-zone pixel changes; glyph readability requires manual review"}
        report.update(status="passed",file=str(final),soft_subtitle_file=str(soft),srt_file=str(sub),wall_seconds=round(time.monotonic()-start,3),subtitle="burned-in plus separate soft-subtitle MP4 and SRT",manual_review_required=True)
        save()
        return final,report
    except Exception as e:
        report.update(status="failed",reason=str(e)[:400]);save();raise
