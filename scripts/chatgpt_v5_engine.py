"""Local-only V5 worker. CLI example: --demo "防火捲門 15秒 直式"."""
import argparse
import json
import re
import time
import traceback
from pathlib import Path
from uuid import uuid4
from filelock import FileLock
from chatgpt_v4_integrated import run_integrated, BASE
from chatgpt_v4_library import atomic_json
from chatgpt_v4_voice_profile import synthesize
from chatgpt_v5_director import parse, match, ROOT, draft
from chatgpt_v5_media import motion, mix, qa, ff, digest, inspect_audio, cues

JOBS=ROOT/"jobs"


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def new_job(prompt, *, demo=False, approved=False, assets=(), voice=None, profile=None,
            script="", style=None, encoder="auto", depth=True):
    spec=parse(prompt)
    spec.update(test=demo,depth=depth,encoder=encoder,caption=style or {"animation":"word"})
    if demo:
        n=spec["seconds"]
        if n not in (15,30,60) or spec["topic"]!="防火捲門":
            raise ValueError("既有測試音檔只支援防火捲門 15、30、60 秒")
        folder=ROOT.parent/"v4-audit"/"merged"/str(n)
        script=read(folder/"task.json")["script"]
        voice=("fixture.wav",(folder/"voice.wav").read_bytes())
        source=next((BASE/"v4-integrated-acceptance").glob("e7626*/candidate-0.png"))
        assets=[("fixture.png",source.read_bytes())]
        profile=None
    elif approved is not True or bool(voice)==bool(profile) or (voice and not script.strip()):
        raise ValueError("須確認授權及選擇一種聲音來源，旁白音檔需附逐字稿")
    from chatgpt_stage4_job import EXTS,MAX_BYTES,MUSIC
    if not 1<=len(assets)<=8 or sum(len(v) for _,v in assets)>MAX_BYTES:
        raise ValueError("請提供 1–8 份素材，合計上限 150 MiB")
    if any(Path(k).suffix.lower() not in EXTS or not 0<len(v)<=45*1024**2 for k,v in assets):
        raise ValueError("素材格式或大小不符")
    if voice and (Path(voice[0]).suffix.lower() not in MUSIC or not 0<len(voice[1])<=25*1024**2):
        raise ValueError("旁白音檔不符")
    job=JOBS/uuid4().hex
    job.mkdir(parents=True)
    spec.update(script=script,profile=profile,rights="technical fixtures only" if demo else "user confirmed local usage",
                assets=[],voice=None)
    for i,(name,data) in enumerate(assets):
        p=job/("asset-"+str(i)+Path(name).suffix.lower())
        p.write_bytes(data)
        spec["assets"].append(dict(name=p.name,sha256=digest(data),source=Path(name).name))
    if voice:
        p=job/("input"+Path(voice[0]).suffix.lower())
        p.write_bytes(voice[1])
        spec.update(voice=p.name,audio_digest=digest(voice[1]))
    atomic_json(job/"request.json",spec)
    atomic_json(job/"state.json",dict(status="等待",progress=0))
    return job


class Director:
    def __init__(self,job,spec):
        self.job,self.spec=job,spec
        self.start=time.monotonic()
        self.log=[]
        self.waited=0
        self.initial_models=None

    def snapshot_models(self):
        from chatgpt_stage3_sources import local_session, OLLAMA
        try:
            with local_session() as session:
                response=session.get(OLLAMA+"/api/ps",timeout=3,allow_redirects=False)
                response.raise_for_status()
                self.initial_models={m["name"] for m in response.json()["models"]}
        except Exception:
            self.log.append("無法確認原始模型狀態，保留服務的卸載策略")

    def release(self,model):
        if self.initial_models is None or model in self.initial_models:
            return
        from chatgpt_stage3_sources import local_session, OLLAMA, LOCAL_MODEL
        if model not in {LOCAL_MODEL,"qwen2.5vl:7b"}:
            return
        try:
            with local_session() as session:
                listing=session.get(OLLAMA+"/api/ps",timeout=3,allow_redirects=False).json()["models"]
                if any(m["name"]==model for m in listing):
                    result=session.post(OLLAMA+"/api/generate",json={"model":model,"keep_alive":0,"stream":False},
                                        timeout=15,allow_redirects=False)
                    result.raise_for_status()
                    self.log.append("釋放本機模型 "+model)
        except Exception:
            self.log.append("服務將自行卸載 "+model)

    def stage(self,status,progress):
        while True:
            paused=(self.job/"pause").exists() and progress<100
            elapsed=round(time.monotonic()-self.start-self.waited,2)
            row=dict(status="暫停" if paused else status,progress=progress,elapsed=elapsed,
                     eta="暫停中" if paused else ("估算中" if progress<18 else round(elapsed*(100-progress)/progress)))
            atomic_json(self.job/"state.json",row)
            if not paused:
                print(json.dumps(row,ensure_ascii=False),flush=True)
                return
            then=time.monotonic()
            time.sleep(1)
            self.waited+=time.monotonic()-then

    def transcript(self,rows):
        self.stage("字幕斷句與本機分鏡",32)

    def align(self,groups,script,matched):
        if not self.spec["test"] or matched:
            return matched
        # Exact known V4 reviewed sample only. Never force substitutions on user audio.
        folder=ROOT.parent/"v4-audit"/"endurance"/"videos"
        ref=cues(folder/f"V4-{self.spec['seconds']}.srt")
        if len(ref)!=len(groups):
            return False
        if any(abs(a-g["start"]-2)>.01 or abs(b-g["end"]-2)>.01 or
               len(t)!=sum(len(w["text"]) for w in g["words"]) for (a,b,t),g in zip(ref,groups)):
            return False
        for (_,_,text),g in zip(ref,groups):
            g["text"]=text
            for w in g["words"]:
                k=len(w["text"])
                w["text"],text=text[:k],text[k:]
        return True

    def arrange(self,plan,assets,eligible,reviews,job):
        self.release("qwen2.5vl:7b")
        self.stage("視覺索引及景深運鏡",51)
        ids=match(plan,eligible,reviews)
        index=ROOT/("demo-index" if self.spec["test"] else "index")
        index.mkdir(exist_ok=True)
        for item,row in zip(self.spec["assets"],reviews):
            atomic_json(index/(item["sha256"]+".json"),dict(asset=item,topic=self.spec["topic"],
                        rights=self.spec["rights"],review=row))
        out=[]
        for shot,i in zip(plan[1:-1],ids):
            name,data=assets[i]
            method="原始影片或動態縮放"
            if self.spec["depth"] and Path(name).suffix.lower() in (".png",".jpg",".jpeg",".webp"):
                try:
                    p,hit=motion(job/f"candidate-{i}{Path(name).suffix.lower()}",shot["end"]-shot["start"],
                                 self.spec["aspect"],self.spec["style"],self.spec["test"])
                    name,data=p.name,p.read_bytes()
                    method="景深視差快取" if hit else "景深視差"
                except Exception as e:
                    self.log.append("景深備援 "+type(e).__name__)
            out.append((name,data))
            shot["motion"]=method
        self.stage("品牌分鏡編碼",65)
        return out,dict(content_indices=ids,method="vision score, description overlap and repetition penalty")

    def finish(self,raw,plan,job):
        self.stage("配樂、音量平衡及字幕燒錄",79)
        output,music=mix(raw,plan,self.spec,job)
        atomic_json(self.job/"music.json",read(music.with_suffix(".json")))
        return output

    def narration(self):
        s=self.spec
        if s["voice"]:
            voice=self.job/s["voice"]
            if voice.resolve().parent!=self.job:
                raise ValueError("不允許外部旁白路徑")
            if digest(voice.read_bytes())!=s["audio_digest"]:
                raise ValueError("旁白檔有變更")
        else:
            if not s["script"]:
                s["script"]=draft(s)
                atomic_json(self.job/"script.json",dict(script=s["script"]))
            from chatgpt_v4_voice_profile import profiles
            if not any(item["id"]==s["profile"] for item in profiles(BASE)):
                raise ValueError("找不到有效的聲音授權設定")
            reference=BASE/"private-voice-profiles"/s["profile"]
            key=digest(json.dumps([s["profile"],s["script"],digest((reference/"reference.wav").read_bytes()),
                                   digest((reference/"profile.json").read_bytes())]).encode())
            folder=ROOT/"speech"
            folder.mkdir(exist_ok=True)
            voice=folder/(key+".wav")
            if not voice.exists():
                data,_=synthesize(BASE,s["profile"],s["script"],consent=True)
                voice.write_bytes(data)
        info=inspect_audio(voice,max_seconds=120)
        if info["peak"]>=.9999:
            self.log.append("原始音檔接近滿刻度，請核聽")
        if s["test"]:
            return voice.name,voice.read_bytes()
        target=s["seconds"]-4
        speed=info["seconds"]/target
        if not .6<=speed<=1.65:
            raise ValueError("旁白長度與目標差距過大，請調整文案")
        out=self.job/"balanced.wav"
        ff("-i",voice,"-af",f"atempo={speed},loudnorm=I=-18:TP=-2:LRA=9,apad","-t",target,
           "-ar",32000,"-ac",1,out)
        return out.name,out.read_bytes()


def execute(job):
    if not re.fullmatch("[a-f0-9]{32}",job.name) or job.resolve()!=JOBS/job.name:
        raise ValueError("非法工作目錄")
    with FileLock(str(job/"worker.lock"),timeout=0):
        spec=read(job/"request.json")
        d=Director(job,spec)
        (BASE/"production/jobs").mkdir(parents=True,exist_ok=True)
        try:
            d.stage("等待本機運算資源",1)
            with FileLock(str(BASE/"production/jobs/.render.lock"),timeout=1200):
                d.waited=time.monotonic()-d.start
                d.stage("準備本人旁白或測試音檔",8)
                d.snapshot_models()
                audio=d.narration()
                assets=[]
                for item in spec["assets"]:
                    path=job/item["name"]
                    if path.resolve().parent!=job or digest(path.read_bytes())!=item["sha256"]:
                        raise ValueError("素材有變更")
                    assets.append((path.name,path.read_bytes()))
                for attempt in range(2):
                    try:
                        d.stage("Whisper 本機語音辨識",18)
                        movie,report=run_integrated(spec["script"],spec["topic"],assets,narration=audio,
                            aspect=spec["aspect"],approved=True,root=job/"renders",cinematic=True,
                            caption_style=spec["caption"],use_script=True,director=d,encoder_mode=spec["encoder"])
                        d.stage("逐幀掃描及確認字幕",93)
                        checks=qa(movie,report,spec)
                        atomic_json(job/"result.json",dict(video=str(movie),srt=report["srt_file"],checks=checks,
                                    seconds=round(time.monotonic()-d.start,3),attempt=attempt+1,
                                    notes=d.log,test=spec["test"],encoder=report["steps"]["render"]["encoder"]))
                        d.stage("技術檢查通過，待人工複核",100)
                        return movie
                    except Exception as exc:
                        with (job/"errors.log").open("a",encoding="utf8") as log:
                            traceback.print_exc(file=log)
                        if attempt or isinstance(exc,FileNotFoundError):
                            raise
                        spec.update(depth=False,encoder="cpu")
                        d.log.append("第一次失敗，改用 CPU 與原始運鏡")
        except Exception as exc:
            atomic_json(job/"state.json",dict(status="失敗",progress=0,error=str(exc)[:350]))
            raise


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo")
    group.add_argument("--job")
    group.add_argument("--prompt",help="本機自然語言指令，必須另附已授權素材")
    parser.add_argument("--approve",action="store_true")
    parser.add_argument("--asset",action="append",type=Path)
    parser.add_argument("--script",default="")
    parser.add_argument("--audio",type=Path)
    parser.add_argument("--profile")
    args=parser.parse_args()
    if args.prompt:
        if not args.approve or not args.asset or len(args.asset)>8 or bool(args.profile)==bool(args.audio):
            parser.error("需確認權利、提供 1–8 份素材及一種旁白來源")
        if any(not p.is_file() or p.is_symlink() or p.stat().st_size>45*1024**2 for p in args.asset):
            parser.error("素材無效")
        if sum(p.stat().st_size for p in args.asset)>150*1024**2:
            parser.error("總容量過大")
        if args.audio and (not args.audio.is_file() or args.audio.is_symlink() or args.audio.stat().st_size>25*1024**2):
            parser.error("旁白無效")
        job=new_job(args.prompt,approved=True,assets=[(p.name,p.read_bytes()) for p in args.asset],
                    voice=(args.audio.name,args.audio.read_bytes()) if args.audio else None,
                    profile=args.profile,script=args.script)
    else:
        job=new_job(args.demo,demo=True) if args.demo else JOBS/args.job
    print(job.name,flush=True)
    print(execute(job),flush=True)
