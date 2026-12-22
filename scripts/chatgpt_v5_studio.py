"""Traditional Chinese local production console. Bind only to loopback."""
import subprocess
import sys
from pathlib import Path

import streamlit as st
from filelock import FileLock, Timeout
from chatgpt_stage4_job import EXTS, MAX_BYTES
from chatgpt_v4_library import library_files, save_assets
from chatgpt_v4_voice_profile import create_profile, profiles
from chatgpt_v4_storyboard import local_models, VISION_MODELS, LOCAL_MODEL
from chatgpt_v5_director import TEMPLATES, draft
from chatgpt_v5_engine import ROOT, JOBS, BASE, new_job, parse, read
from chatgpt_v5_stock import collect, QUERIES

st.set_page_config(page_title="翔越影像工作室 • PRO V5", layout="wide")
JOBS.mkdir(parents=True,exist_ok=True)
library=BASE/"enterprise-assets"


def launch(job):
    with (job/"worker.log").open("ab") as log:
        subprocess.Popen([sys.executable,"-X","utf8",str(Path(__file__).with_name("chatgpt_v5_engine.py")),
                          "--job",job.name],stdout=log,stderr=subprocess.STDOUT,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    st.session_state.active=job.name


def safe_file(job,path):
    p=Path(path)
    if p.resolve()!=p or job not in p.parents or not p.is_file():
        raise ValueError("找不到本機成品")
    return p


@st.fragment(run_every=3)
def monitor(job):
    state=read(job/"state.json")
    st.progress(state["progress"]/100,text=state["status"])
    st.caption(f"任務 {job.name[:8]}　已用 {state.get('elapsed',0)} 秒　預估剩餘 {state.get('eta','—')} 秒")
    if state.get("error"):
        st.error(state["error"])
    if state["progress"]==100:
        result=read(job/"result.json")
        st.caption("測試影片，禁止作為正式產品展示" if result["test"] else "請核對字幕、音色及授權後再發布")
        movie=safe_file(job,result["video"])
        st.video(str(movie))
        st.code(str(movie))
        st.download_button("下載影片",movie.read_bytes(),job.name+".mp4","video/mp4")
        st.download_button("下載字幕",safe_file(job,result["srt"]).read_bytes(),job.name+".srt")
        st.json(result["checks"],expanded=False)
        return
    flag=job/"pause"
    if flag.exists():
        if st.button("繼續製作"):
            flag.unlink(missing_ok=True)
    elif st.button("下一階段暫停"):
        flag.touch()
    try:
        with FileLock(str(job/"worker.lock"),timeout=0):
            if st.button("重新執行未完成任務"):
                flag.unlink(missing_ok=True)
                launch(job)
    except Timeout:
        pass


@st.fragment(run_every=5)
def gpu():
    try:
        line=subprocess.check_output(["nvidia-smi","--query-gpu=utilization.gpu,memory.used,memory.total",
            "--format=csv,noheader,nounits"],text=True,timeout=3,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        u,m,t=map(int,line.strip().split(","))
        st.metric("GPU 使用率",f"{u}%")
        st.progress(min(m/t,1.),text=f"顯存 {m:,} / {t:,} MiB")
    except Exception:
        st.caption("無法讀取 NVIDIA 狀態")


with st.sidebar:
    st.title("翔越  /  PRO V5")
    st.caption("本機影像工作室")
    page=st.radio("工作區",["智慧製片","任務與成品","企業素材庫","專屬聲音","模型管理"])
    st.divider()
    gpu()
    st.caption("僅限本機使用　｜　公開素材搜尋須手動啟動")

st.title(page)
if page=="智慧製片":
    st.caption("輸入製片需求，或直接貼上 ChatGPT 整理的指令。")
    prompt=st.text_area("製片指令","製作 15 秒防火捲門直式短片，工業科技風格",max_chars=500)
    try:
        spec=parse(prompt)
    except ValueError as e:
        st.error(str(e))
        st.stop()
    cols=st.columns(4)
    for col,key,label in zip(cols,["template","seconds","aspect","style"],["模板","秒數","比例","風格"]):
        col.metric(label,spec[key])
    st.caption("建議鏡頭　"+spec["shots"])
    demo=st.toggle("技術測試模式",value=True)
    assets=[]
    profile=voice=None
    approved=False
    script=""
    if demo:
        st.info("使用本機捲門示意圖和測試語音，僅支援防火捲門 15、30、60 秒。測試片保留識別標示。")
    else:
        if st.button("本機撰寫文案"):
            try:
                st.session_state.copy_text=draft(spec)
                st.caption(spec["writer"])
            except Exception as exc:
                st.error(str(exc))
        script=st.text_area("旁白逐字稿（私人聲音可留空自動撰寫）",key="copy_text",max_chars=500)
        files=library_files(library,EXTS,45*1024**2)
        selected=st.multiselect("本機授權素材",list(files),max_selections=8)
        uploads=st.file_uploader("加入照片或影片",type=[x[1:] for x in EXTS],accept_multiple_files=True)
        if len(uploads)+len(selected)>8 or sum(x.size for x in uploads)+sum(files[k].stat().st_size for k in selected)>MAX_BYTES:
            st.error("最多 8 份，總計 150 MiB")
            st.stop()
        assets=[(k,files[k].read_bytes()) for k in selected]+[(x.name,x.getvalue()) for x in uploads]
        if st.radio("聲音來源",["錄音","專屬參考音色"],horizontal=True)=="錄音":
            f=st.audio_input("錄製旁白") or st.file_uploader("旁白音檔",type=["wav","mp3","m4a"])
            if f:
                voice=(f.name,f.getvalue())
        else:
            own={x["name"]+" · "+x["id"][:6]:x["id"] for x in profiles(BASE)}
            profile=own.get(st.selectbox("已授權音色",list(own)))
            st.caption("請先啟動本機 GPT-SoVITS。使用參考音色，不會訓練新模型。")
        approved=st.checkbox("我已逐一確認素材、聲音、授權與本次使用目的")
    with st.expander("進階自訂"):
        enc=st.selectbox("編碼策略",["auto","gpu","cpu"],format_func=lambda x:{"auto":"智慧選擇","gpu":"NVIDIA 優先","cpu":"處理器"}[x])
        depth=st.checkbox("AI 景深分層運鏡",value=True)
        style=dict(animation=st.selectbox("字幕動畫",["word","fade","none"],format_func=lambda x:{"word":"逐詞強調","fade":"淡入淡出","none":"靜態"}[x]),
                   size=st.slider("字幕字級",40,84,64),position=st.slider("字幕高度百分比",55,90,85),
                   text_color=st.color_picker("字幕顏色","#FFFFFF"),highlight_color=st.color_picker("重點顏色","#D9B56B"),
                   background=st.checkbox("字幕底色",True),background_opacity=st.slider("底色不透明度",0,100,72))
        st.write("可用模板　"+"、".join(TEMPLATES))
    if st.button("一鍵製作影片",type="primary",disabled=not(demo or approved)):
        try:
            launch(new_job(prompt,demo=demo,approved=approved,assets=assets,voice=voice,profile=profile,
                           script=script,style=style,encoder=enc,depth=depth))
        except Exception as exc:
            st.error(str(exc))
    if st.session_state.get("active"):
        monitor(JOBS/st.session_state.active)
elif page=="任務與成品":
    choices={}
    for p in sorted(JOBS.glob("*/request.json"),key=lambda f:f.stat().st_mtime,reverse=True):
        try:
            if p.resolve()!=p or not (p.parent/"state.json").exists():
                continue
            s=read(p)
            label="測試" if s["test"] else "待審"
            choices[f"{label} · {s['template']} · {s['seconds']} 秒 · {p.parent.name[:8]}"]=p.parent
        except (ValueError,OSError,KeyError):
            continue
    if choices:
        monitor(choices[st.selectbox("選擇任務",list(choices))])
    else:
        st.info("尚無任務")
elif page=="專屬聲音":
    st.caption("限本人或明確授權的清晰人聲，3–10 秒，僅儲存於本機。")
    name=st.text_input("參考音色名稱")
    text=st.text_area("逐字稿")
    f=st.audio_input("錄製參考音") or st.file_uploader("匯入參考音檔",type=["wav","mp3","m4a"])
    consent=st.checkbox("我是聲音本人或已取得錄製與合成授權")
    if st.button("檢查錄音並建立設定",disabled=not(f and consent and text and name)):
        try:
            item=create_profile(BASE,name,(f.name,f.getvalue()),text,consent=consent)
            st.success(f"完成，音長 {item['seconds']:.2f} 秒")
        except Exception as e:
            st.error(str(e))
    for item in profiles(BASE):
        st.write(item["name"],item["seconds"])
elif page=="企業素材庫":
    inputs=st.file_uploader("本機照片與影片",accept_multiple_files=True,type=[x[1:] for x in EXTS])
    if st.button("確認權利並保存",disabled=not inputs):
        try:
            if sum(x.size for x in inputs)>MAX_BYTES:
                raise ValueError("素材過大")
            save_assets(library,[(x.name,x.getvalue()) for x in inputs],EXTS)
            st.success("已匯入，製作時將進行本機分類")
        except Exception as e:
            st.error(str(e))
    st.code(str(library))
    st.write(list(library_files(library,EXTS,45*1024**2)))
    for p in (ROOT/"index").glob("*.json"):
        st.json(read(p),expanded=False)
    with st.expander("外部免費素材候選"):
        query=st.selectbox("公開搜尋詞",QUERIES)
        keys={k:st.text_input(k+" 免費金鑰（選填）",type="password") for k in ("Pixabay","Pexels")}
        if st.button("只送出上述公開詞並下載至待審區"):
            try:
                file,row=collect(query,keys)
                st.code(str(file))
                st.json(row)
            except ValueError as exc:
                st.warning(str(exc))
else:
    try:
        st.write("本機 Ollama",local_models(VISION_MODELS|{LOCAL_MODEL}))
    except Exception:
        st.warning("Ollama 尚未啟動")
    for name,path in [("深度模型",ROOT/"depth.onnx"),("Whisper",BASE/"optional-ai/whisper-base/model.bin"),
                      ("GPT-SoVITS",BASE/"optional-ai/GPT-SoVITS")]:
        st.write(name,"已找到檔案" if path.exists() else "未安裝")
    st.caption("模型檔案存在不代表服務已啟動。語音合成使用本機 9880 連接埠。")
