"""Keyless Wikimedia Commons image search; user reviews individual licenses."""
from urllib.parse import urlparse
from html import unescape
import re
import requests
from PIL import Image
from io import BytesIO

API="https://commons.wikimedia.org/w/api.php"
HEADERS={"User-Agent":"MoneyPrinterTurbo-LocalStudio/4 (interactive user-selected Wikimedia Commons media)"}
LICENSES={"CC BY 4.0","CC BY 3.0","CC BY 2.0","CC BY-SA 4.0","CC BY-SA 3.0","CC BY-SA 2.0","CC0","Public domain"}
def plain(value):
    return unescape(re.sub(r"<[^>]*>","",str(value or "")))[:500]

def search_images(query):
    if not isinstance(query,str) or not 1<=len(query.strip())<=100: raise ValueError("請輸入公開素材搜尋關鍵字")
    params={"action":"query","generator":"search","gsrsearch":query+" filetype:bitmap","gsrnamespace":6,"gsrlimit":10,"prop":"imageinfo","iiprop":"url|mime|size|extmetadata","iiurlwidth":1280,"format":"json","formatversion":2}
    with requests.get(API,params=params,headers=HEADERS,timeout=25,allow_redirects=False) as res:
        if res.status_code!=200: raise RuntimeError("Commons API 目前不可用")
        payload=res.json()
    rows=[]
    for page in payload.get("query",{}).get("pages",[]):
        for info in page.get("imageinfo",[])[:1]:
            m=info.get("extmetadata",{})
            get=lambda k:plain(m.get(k,{}).get("value",""))
            lic=get("LicenseShortName")
            url=info.get("thumburl") or info.get("url","")
            if lic not in LICENSES or not get("Artist") and lic not in ("Public domain","CC0"): continue
            if info.get("mime") not in ("image/jpeg","image/png","image/webp"): continue
            if min(info.get("width",0),info.get("height",0))<480: continue
            if not trusted(url): continue
            rows.append({"title":page["title"],"url":url,"page":info.get("descriptionurl",""),"author":get("Artist"),"license":lic,"license_url":get("LicenseUrl"),"note":"Verify source, attribution, commercial and share-alike conditions; not a company product."})
    return rows

def trusted(url):
    p=urlparse(url)
    return p.scheme=="https" and p.hostname=="upload.wikimedia.org" and not p.username and not p.password and p.port in (None,443)

def download_image(row):
    if row.get("license") not in LICENSES or not trusted(row["url"]): raise ValueError("來源或授權未通過")
    data=bytearray()
    with requests.get(row["url"],headers=HEADERS,stream=True,timeout=(10,45),allow_redirects=False) as res:
        if res.status_code!=200 or not res.headers.get("Content-Type","").startswith("image/"): raise RuntimeError("圖片下載失敗")
        for chunk in res.iter_content(65536):
            data.extend(chunk)
            if len(data)>20*1024*1024: raise ValueError("圖片超過 20 MiB")
    with Image.open(BytesIO(data)) as im:
        if min(im.size)<480 or im.width*im.height>25000000: raise ValueError("圖片尺寸不符")
        im.load()
        out=BytesIO();im.convert("RGB").save(out,"JPEG",quality=92)
    return out.getvalue()
