"""Local storyboard suggestions and optional vision-model review.
Only installed allowlisted local models are accepted; scores are not calibrated.
"""
import base64
import json
import re
import subprocess
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageOps
from imageio_ffmpeg import get_ffmpeg_exe
from chatgpt_stage3_sources import OLLAMA,LOCAL_MODEL,local_session,stock_search
from chatgpt_stage4_ai import count,profile,relevance,match_stock

VISION_MODELS={"llava:7b","llava:latest","minicpm-v:latest","qwen2.5vl:3b","qwen2.5vl:7b","qwen2.5vl:latest"}
INTENTS={"product":"產品展示","manufacture":"製作工藝","installation":"安裝環境","architecture":"建築環境","closing":"品牌收尾"}
BROLL={"manufacture":"industrial factory","installation":"building interior","architecture":"modern architecture","closing":"modern architecture"}

def local_models(allowed):
    with local_session() as s:
        r=s.get(OLLAMA+"/api/tags",timeout=5,allow_redirects=False)
        if r.status_code!=200: raise RuntimeError("Ollama 本機服務不可用")
        return sorted({x["name"] for x in r.json().get("models",[]) if x.get("name") in allowed and x.get("size",0)>0 and not x.get("remote_host")})

def generate_json(model,prompt,images=None):
    allowed=VISION_MODELS if images else {LOCAL_MODEL}
    if model not in local_models(allowed): raise ValueError("指定本機模型尚未安裝")
    payload={"model":model,"prompt":prompt,"format":"json","stream":False,"options":{"temperature":0,"num_predict":500}}
    if images: payload["images"]=images
    with local_session() as s:
        r=s.post(OLLAMA+"/api/generate",json=payload,timeout=(5,180),allow_redirects=False)
        if r.status_code!=200: raise RuntimeError("本機模型未完成推論")
        data=r.json()
    if not data.get("done") or not isinstance(data.get("response"),str): raise ValueError("模型結果不完整")
    return json.loads(data["response"])

def split_script(script,seconds):
    if not isinstance(script,str) or not 1<=len(script.strip())<=2000 or seconds not in (15,30,60): raise ValueError("腳本或預計秒數不正確")
    sentences=[s for s in re.findall(r"[^。！？；\n]+[。！？；]?|[。！？；]+|\n+",script.strip()) if s.strip()]
    if not sentences: raise ValueError("腳本無有效分鏡")
    limit=min(8,max(2,seconds//5))
    while len(sentences)>limit:
        i=min(range(len(sentences)-1),key=lambda j:count(sentences[j]+sentences[j+1]))
        sentences[i:i+2]=[sentences[i]+sentences[i+1]]
    weights=[max(1,count(t)) for t in sentences]
    cursor=0.0; scenes=[]
    for i,(text,weight) in enumerate(zip(sentences,weights)):
        end=seconds if i==len(sentences)-1 else round(cursor+seconds*weight/sum(weights),3)
        scenes.append({"scene":i+1,"text":text,"start":cursor,"end":end,"intent":"product" if profile(text)!="general" else "architecture"})
        cursor=end
    return scenes

def storyboard(script,seconds,*,use_ai=True):
    scenes=split_script(script,seconds)
    if use_ai:
        # The model classifies existing sentences, never rewrites the original text.
        request=[{"scene":s["scene"],"text":s["text"]} for s in scenes]
        prompt="依各段旁白選擇分鏡類型。只回傳 JSON {\"scenes\":[{\"scene\":1,\"intent\":\"product\"}]}，intent 限 product, manufacture, installation, architecture, closing。每段都要分類，不新增或刪除段落。旁白："+json.dumps(request,ensure_ascii=False)
        out=generate_json(LOCAL_MODEL,prompt)
        rows=out.get("scenes",[])
        if not isinstance(rows,list) or len(rows)!=len(scenes): raise ValueError("AI 分鏡數量不符")
        mapping={}
        for row in rows:
            if type(row.get("scene")) is not int or row["scene"] in mapping or row.get("intent") not in INTENTS: raise ValueError("AI 分鏡格式不符")
            mapping[row["scene"]]=row["intent"]
        if set(mapping)!=set(range(1,len(scenes)+1)): raise ValueError("AI 分鏡編號不符")
        for s in scenes: s["intent"]=mapping[s["scene"]]
    context=profile(script)
    for s in scenes:
        # Explicit product sentences never downgrade to B-roll.
        if profile(s["text"])!="general": s["intent"]="product"
        s["context"]=context
        s["timing"]="estimated_not_audio_aligned"
        s["method"]="local_ollama" if use_ai else "rule_based"
    return scenes

def scene_stock(scene,key):
    intent=scene["intent"]
    if intent=="product":
        topic={"fire":"防火捲門","flood":"防水閘門"}.get(scene["context"],scene["text"])
        return match_stock("Pixabay",key,topic)[:3]
    # Only send fixed public search terms, never the full script.
    rows=stock_search("Pixabay",key,BROLL[intent])
    return [{**r,"matched_query":BROLL[intent],"visual_review":"pending","usage":"generic_broll_not_company_product"} for r in rows if relevance(r,"general")>=60][:3]

def frame_images(path):
    path=Path(path)
    if path.suffix.lower() in (".jpg",".jpeg",".png",".webp"):
        with Image.open(path) as im:
            im=ImageOps.exif_transpose(im).convert("RGB");im.thumbnail((640,640))
            buf=BytesIO();im.save(buf,"JPEG",quality=85)
            return [base64.b64encode(buf.getvalue()).decode("ascii")]
    from moviepy import VideoFileClip
    with VideoFileClip(str(path)) as clip:
        if not 0<clip.duration<=600: raise ValueError("影片長度需在 10 分鐘內")
        times=[clip.duration*x for x in (.15,.5,.85)]
    results=[]
    for t in times:
        args=[get_ffmpeg_exe(),"-hide_banner","-nostdin","-loglevel","error","-ss",str(t),"-i",str(path),"-frames:v","1","-vf","scale=640:640:force_original_aspect_ratio=decrease","-f","image2pipe","-vcodec","mjpeg","pipe:1"]
        result=subprocess.run(args,capture_output=True,check=True,timeout=30)
        if not result.stdout: raise ValueError("無法取樣影片影格")
        results.append(base64.b64encode(result.stdout).decode("ascii"))
    return results

def visual_review(path,model,topic):
    if topic not in ("防火捲門","防水閘門","建築防護","企業形象","工程實績"): raise ValueError("未知主題")
    images=frame_images(path)
    prompt=f"檢查提供的影片影格是否適合「{topic}」主題。不要依文字標籤猜測，不判定認證或品牌。分數0至100只是視覺相關性：0完全無關，50一般背景，80以上清楚呈現相關產品。若土方開挖、採礦或不相關則低分。只輸出 JSON {{\"score\":整數,\"description\":\"繁體中文短句\",\"uncertain\":布林值}}。"
    # Evaluate each sampled frame independently (single-image models compatible).
    scores=[]
    for frame in images:
        row=generate_json(model,prompt,[frame])
        if type(row.get("score")) is not int or not 0<=row["score"]<=100 or type(row.get("uncertain")) is not bool or not isinstance(row.get("description"),str): raise ValueError("影像模型格式不正確")
        scores.append({"score":row["score"],"description":row["description"][:200],"uncertain":row["uncertain"]})
    return {"model":model,"score":round(sum(x["score"] for x in scores)/len(scores)),"frames":scores,"manual_review_required":True,"scope":"model heuristic, not certification or probability"}
