"""Optional free stock APIs and local Ollama. No automatic sign-up or model downloads."""
from urllib.parse import urlparse
import requests

OLLAMA="http://127.0.0.1:11434"
LOCAL_MODEL="qwen2.5:1.5b"
STOCK_HOSTS={"videos.pexels.com","images.pexels.com","www.pexels.com","cdn.pixabay.com","videos.pixabay.com","player.vimeo.com"}

def local_session():
    session=requests.Session()
    session.trust_env=False
    return session

def ollama_models():
    with local_session() as s:
        r=s.get(OLLAMA+"/api/tags",timeout=5,allow_redirects=False)
        r.raise_for_status()
        return [x["name"] for x in r.json().get("models",[]) if x.get("name")==LOCAL_MODEL and x.get("size",0)>0 and not x.get("remote_host")]

def draft_script(topic,model,seconds):
    if not isinstance(topic,str) or not 1<=len(topic.strip())<=400 or seconds not in (15,30,60):
        raise ValueError("主題或長度不正確")
    if model != LOCAL_MODEL or model not in ollama_models():
        raise ValueError("請先安裝本機 Ollama 模型")
    prompt=f"以台灣繁體中文寫一段約 {seconds} 秒的影片口播稿，主題：{topic}。只回傳口播稿，不要標題、分鏡、Markdown，不編造工程認證或性能數字。"
    with local_session() as s:
        r=s.post(OLLAMA+"/api/generate",json={"model":model,"prompt":prompt,"stream":False,"options":{"num_predict":600}},timeout=(5,180),allow_redirects=False)
        r.raise_for_status()
        text=r.json().get("response","").strip()
        if not text or len(text)>2000 or not any("\u4e00"<=ch<="\u9fff" for ch in text):
            raise ValueError("模型未回傳有效稿件")
        return text

def stock_search(provider,key,query):
    if not key or not 1<=len(query.strip())<=100:
        raise ValueError("請填寫免費素材 API Key 與搜尋詞")
    try:
        if provider=="Pexels":
            r=requests.get("https://api.pexels.com/videos/search",headers={"Authorization":key},params={"query":query,"per_page":8},timeout=20,allow_redirects=False)
            r.raise_for_status()
            rows=[]
            for v in r.json().get("videos",[]):
                files=[x for x in v.get("video_files",[]) if x.get("file_type")=="video/mp4" and min(x.get("width") or 0,x.get("height") or 0)>=480 and x.get("link")]
                if files:
                    f=min(files,key=lambda x:abs((x["width"] or 0)*(x["height"] or 0)-720*1280))
                    rows.append({"id":str(v["id"]),"url":f["link"],"page":v.get("url",""),"credit":v.get("user",{}).get("name",""),"size":f'{f["width"]}×{f["height"]}'})
            return rows
        if provider=="Pixabay":
            r=requests.get("https://pixabay.com/api/videos/",params={"key":key,"q":query,"per_page":8,"safesearch":"true"},timeout=20,allow_redirects=False)
            r.raise_for_status()
            rows=[]
            for v in r.json().get("hits",[]):
                files=[x for x in v.get("videos",{}).values() if min(x.get("width") or 0,x.get("height") or 0)>=480 and x.get("url")]
                if files:
                    f=min(files,key=lambda x:abs(x["width"]*x["height"]-720*1280))
                    rows.append({"id":str(v["id"]),"url":f["url"],"page":v.get("pageURL",""),"credit":v.get("user",""),"tags":v.get("tags",""),"size":f'{f["width"]}×{f["height"]}'})
            return rows
        raise ValueError("未知素材來源")
    except requests.RequestException:
        raise ValueError("素材搜尋失敗：請檢查 API Key、網路及免費額度") from None

def download_stock(row,limit=45*1024*1024):
    p=urlparse(row["url"])
    if p.scheme!="https" or p.hostname not in STOCK_HOSTS or p.username or p.password or p.port not in (None,443):
        raise ValueError("素材來源不在允許清單；可從原網站手動下載")
    try:
        with requests.get(row["url"],stream=True,timeout=(10,60),allow_redirects=False) as r:
            if r.status_code!=200:
                raise ValueError("素材下載失敗或需重新導向")
            if not r.headers.get("Content-Type","").lower().startswith(("video/","application/octet-stream")):
                raise ValueError("素材並非影片")
            data=bytearray()
            for chunk in r.iter_content(256*1024):
                data.extend(chunk)
                if len(data)>limit:
                    raise ValueError("素材超過單檔下載上限 45 MiB")
            if not data:
                raise ValueError("素材為空")
            return ("stock.mp4",bytes(data))
    except requests.RequestException:
        raise ValueError("素材下載失敗") from None
