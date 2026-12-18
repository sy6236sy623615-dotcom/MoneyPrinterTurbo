"""Keyless Wikimedia Commons image search; user reviews individual licenses."""
from urllib.parse import urlparse
from html import unescape
import re
import os
import time
import json
from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import requests
from PIL import Image
from io import BytesIO

API="https://commons.wikimedia.org/w/api.php"
HEADERS={"User-Agent":"MoneyPrinterTurbo-LocalStudio/4 (interactive user-selected Wikimedia Commons media)"}
LICENSES={"CC BY 4.0","CC BY 3.0","CC BY 2.0","CC BY-SA 4.0","CC BY-SA 3.0","CC BY-SA 2.0","CC0","Public domain"}

class CommonsDeferred(RuntimeError):
    """Service requested backoff; do not retry other images or queries."""

def cooldown_path():
    root=Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local"/"share")/"MPT-ChatGPT"
    return root/"commons-cooldown.json"

def check_cooldown():
    path=cooldown_path()
    try:
        until=float(json.loads(path.read_text(encoding="utf-8"))["until"])
    except (OSError,ValueError,KeyError,TypeError):
        return
    if until>time.time():
        raise CommonsDeferred("Commons 暫停請求至 "+datetime.fromtimestamp(until).astimezone().isoformat(timespec="seconds")+"；可使用 Pixabay 或本機素材")

def defer(reason, retry_after=None):
    now=time.time()
    delay=3600 # conservative local default, not a server-provided duration
    if retry_after:
        try:
            delay=max(0,float(retry_after))
        except (ValueError,TypeError):
            try:
                stamp=parsedate_to_datetime(retry_after)
                if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=timezone.utc)
                delay=max(0,stamp.timestamp()-now)
            except (ValueError,TypeError,OverflowError): pass
    if not __import__("math").isfinite(delay): delay=3600
    until=now+max(60,delay)
    path=cooldown_path()
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps({"until":until,"reason":reason}),encoding="utf-8")
    raise CommonsDeferred(reason+"；已停止本輪請求，最早於 "+datetime.fromtimestamp(until).astimezone().isoformat(timespec="seconds")+" 再檢查")

def check_response(res):
    if res.status_code in (429,503):
        defer("Commons HTTP "+str(res.status_code),res.headers.get("Retry-After"))


def plain(value):
    return unescape(re.sub(r"<[^>]*>","",str(value or "")))[:500]

def search_images(query, diagnostics=None):
    if not isinstance(query,str) or not 1<=len(query.strip())<=100: raise ValueError("請輸入公開素材搜尋關鍵字")
    check_cooldown()
    params={"action":"query","generator":"search","gsrsearch":query+" filetype:bitmap","gsrnamespace":6,"gsrlimit":20,"prop":"imageinfo","iiprop":"url|mime|size|extmetadata","iiurlwidth":1280,"format":"json","formatversion":2}
    with requests.get(API,params=params,headers=HEADERS,timeout=25,allow_redirects=False) as res:
        check_response(res)
        if res.status_code!=200: raise RuntimeError(f"Commons search HTTP {res.status_code}")
        payload=res.json()
    if payload.get("error"):
        code=str(payload["error"].get("code","unknown"))
        if code in ("cirrussearch-too-busy-error","maxlag","ratelimited"): defer("Commons API: "+code)
        raise RuntimeError("Commons API: "+code)
    rows=[]
    pages=payload.get("query",{}).get("pages",[])
    stats={"pages":len(pages),"license_or_author":0,"mime":0,"dimensions":0,"url":0,"eligible":0}
    for page in pages:
        for info in page.get("imageinfo",[])[:1]:
            m=info.get("extmetadata",{})
            get=lambda k:plain(m.get(k,{}).get("value",""))
            lic=get("LicenseShortName")
            url=info.get("thumburl") or info.get("url","")
            if lic not in LICENSES or not get("Artist") and lic not in ("Public domain","CC0"):
                stats["license_or_author"]+=1;continue
            if info.get("mime") not in ("image/jpeg","image/png","image/webp"):
                stats["mime"]+=1;continue
            if min(info.get("width",0),info.get("height",0))<480:
                stats["dimensions"]+=1;continue
            if not trusted(url):
                stats["url"]+=1;continue
            rows.append({"title":page["title"],"url":url,"page":info.get("descriptionurl",""),"author":get("Artist"),"license":lic,"license_url":get("LicenseUrl"),"note":"Verify source, attribution, commercial and share-alike conditions; not a company product."})
    stats["eligible"]=len(rows)
    if diagnostics is not None: diagnostics.update(stats)
    return rows

def trusted(url):
    p=urlparse(url)
    return p.scheme=="https" and p.hostname=="upload.wikimedia.org" and not p.username and not p.password and p.port in (None,443)

def download_image(row):
    if row.get("license") not in LICENSES or not trusted(row["url"]): raise ValueError("來源或授權未通過")
    check_cooldown()
    data=bytearray()
    with requests.get(row["url"],headers=HEADERS,stream=True,timeout=(10,45),allow_redirects=False) as res:
        check_response(res)
        if res.status_code!=200 or not res.headers.get("Content-Type","").startswith("image/"): raise RuntimeError(f"Commons image download HTTP {res.status_code} / invalid content type")
        for chunk in res.iter_content(65536):
            data.extend(chunk)
            if len(data)>20*1024*1024: raise ValueError("圖片超過 20 MiB")
    with Image.open(BytesIO(data)) as im:
        if min(im.size)<480 or im.width*im.height>25000000: raise ValueError("圖片尺寸不符")
        im.load()
        out=BytesIO();im.convert("RGB").save(out,"JPEG",quality=92)
    return out.getvalue()
