"""Local script quality and optional stock matching. No paid model or remote LLM."""
import re
import os
import ctypes
from chatgpt_stage3_sources import LOCAL_MODEL, OLLAMA, local_session, ollama_models, stock_search

LIMITS={15:(35,50),30:(70,100),60:(140,200)}
def traditional(text):
    if os.name=="nt":
        fn=ctypes.windll.kernel32.LCMapStringEx
        fn.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_wchar_p,ctypes.c_int,ctypes.POINTER(ctypes.c_wchar),ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ssize_t]
        fn.restype=ctypes.c_int
        n=fn("zh-TW",0x04000000,text,-1,None,0,None,None,0)
        if n<=0: raise RuntimeError("Windows Chinese conversion unavailable")
        buf=ctypes.create_unicode_buffer(n)
        if not fn("zh-TW",0x04000000,text,-1,buf,n,None,None,0):
            raise RuntimeError("Windows Chinese conversion failed")
        text=buf.value
    return text.replace("視頻","影片").replace("質量","品質").replace("信息","資訊").replace("智能","智慧").replace("軟件","軟體").replace("網絡","網路")

def count(text):
    return len(re.findall(r"[\u3400-\u9fffA-Za-z0-9]",text))

def clean(text):
    text=traditional(text.strip())
    if re.search(r"(?m)^\s*(?:#|[-*•]\s|\d+[.、]|好的[，,：:]|以下[是為]|旁白[：:])",text) or any(x in text for x in ("**","__",chr(96))):
        raise ValueError("模型輸出含標題、條列或 Markdown")
    return re.sub(r"\s+"," ",text).strip()

def draft_script(topic,model,seconds):
    if not isinstance(topic,str) or not 1<=len(topic.strip())<=400 or seconds not in LIMITS:
        raise ValueError("主題或長度不正確")
    if model!=LOCAL_MODEL or model not in ollama_models(): raise ValueError("本機模型未就緒")
    lo,hi=LIMITS[seconds]
    prompt=f"你是台灣企業影片編劇。只輸出一段可直接朗讀的繁體中文旁白，不要標題、條列、Markdown、開場說明。嚴格限制中文字與英數合計 {lo} 到 {hi} 字，不計標點。不得編造產品規格、認證或承諾。主題：{topic}"
    for attempt in range(3):
        with local_session() as s:
            r=s.post(OLLAMA+"/api/generate",json={"model":model,"prompt":prompt,"stream":False,"options":{"num_predict":min(500,hi*3),"temperature":0.3}},timeout=(5,180),allow_redirects=False)
            r.raise_for_status()
        try:
            text=clean(r.json().get("response",""))
            if lo<=count(text)<=hi and re.search(r"[\u3400-\u9fff]",text) and text[-1:] in "。！？":
                return text
        except ValueError:
            pass
        prompt+=f"\n上次未符合格式或字數。重新寫成約 {(lo+hi)//2} 字的一段完整旁白，最後加句號。"
    raise ValueError("三次生成均未符合字數或格式，請調整主題或手動編輯；不會截斷稿件冒充通過")

TERMS=(("防火捲門","industrial rolling shutter"),("防水閘門","flood barrier"),("防火","fire protection"),("防水","flood protection"),("施工","construction"),("工廠","factory"),("建築","architecture"),("維護","building maintenance"),("安全","building safety"))
def queries_for(text):
    found=[]
    for word,query in TERMS:
        if word in text and query not in found: found.append(query)
    return found[:3] or ["architecture"]

def match_stock(provider,key,script):
    # Keyword-based matching; not a visual-semantic classifier. No private script sent.
    rows=[];seen=set()
    for query in queries_for(script):
        for row in stock_search(provider,key,query)[:3]:
            if row["id"] not in seen:
                rows.append({**row,"matched_query":query});seen.add(row["id"])
    return rows[:8]
