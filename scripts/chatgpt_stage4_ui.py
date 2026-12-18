"""Traditional Chinese Stage 4 studio. Start on loopback only."""
import json
import os
from pathlib import Path
import sys
import streamlit as st
from filelock import FileLock, Timeout

sys.path.insert(0,str(Path(__file__).resolve().parent))
from chatgpt_stage4_job import DEFAULTS, CHOICES, HISTORY, MAX_BYTES, parse_job, run_job, history
from chatgpt_stage3_sources import ollama_models,stock_search,download_stock
from chatgpt_stage4_ai import draft_script,count,match_stock,queries_for,LIMITS

st.set_page_config(page_title="MoneyPrinterTurbo PRO｜本機影片工作室",page_icon="🎬",layout="wide")
st.title("MoneyPrinterTurbo PRO｜第四階段")
st.caption("BLACK & GOLD STUDIO  ·  繁體中文  ·  本機影片工作室")
st.info("素材和成品保存在本機。啟用 Edge TTS 或素材搜尋時會連接外部服務，請勿傳送機密文字。Ollama 必須已在本機安裝模型。")
edit,archive,diagnostics,advanced_tab=st.tabs(["影片製作","影片歷史","串接驗收","AI 進階工作室"])
with edit:
    with st.expander("翔越產品宣傳快速製作",expanded=False):
        st.caption("選擇產品模板後，請上傳公司實際產品照片或影片；不使用網路示意圖冒充實品。")
        preset=st.radio("產品類型",["防火捲門","防水閘門"],horizontal=True)
        if st.button("套用約30秒企業宣傳模板"):
            script_preset={
                "防火捲門":"建築安全，從每一個細節開始。翔越防火捲門，重視設計、製作與現場施工的每一道工序。我們以專業工藝，回應不同建築空間的防護需求，讓安全與美學融入日常。翔越，與您共同打造更安心的建築環境。",
                "防水閘門":"面對降雨與積水風險，建築防護需要提前規劃。翔越防水閘門，重視現場條件、產品設計與安裝細節。我們以專業工藝，回應不同空間的防水需求，讓日常使用與建築美學並重。翔越，為建築安全多一份用心。"}[preset]
            q=parse_job(json.dumps(dict(script=script_preset,title=preset,aspect="9:16",voice=True,voice_type="female",brand="sy",brand_style="fire" if preset=="防火捲門" else "flood",brand_outro=True,brand_visual="premium",transition="fade-in",product_motion="push_in",fit="contain",clip_duration=5),ensure_ascii=False))
            for k,v in q.items(): st.session_state[k]=v
            st.session_state["stock_rows"]=[]
            st.success("已套用設定，請加入實際產品照片及確認旁白內容。")
    with st.expander("ChatGPT 任務匯入"):
        raw=st.text_area("貼上 JSON",placeholder='{"script":"影片旁白","aspect":"9:16","voice":false}')
        job_file=st.file_uploader("或選擇 ChatGPT 下載的 JSON 任務檔",type=["json"],key="job_file")
        if st.button("匯入設定，不執行"):
            try:
                if job_file and job_file.size>20000: raise ValueError("任務檔過大")
                source=job_file.getvalue().decode("utf-8-sig") if job_file else raw
                for k,v in parse_job(source).items(): st.session_state[k]=v
                st.session_state["stock_rows"]=[]
                st.success("已匯入，請確認素材與設定")
            except (ValueError,TypeError) as e: st.error(str(e))
    with st.expander("AI 腳本｜本機 Ollama"):
        topic=st.text_input("影片主題",max_chars=400)
        seconds=st.selectbox("預計秒數（文案估計）",[15,30,60])
        if st.button("讀取本機模型"):
            try: st.session_state["models"]=ollama_models()
            except Exception: st.error("未連接 Ollama，請先在本機啟動並安裝免費模型；亦可使用 ChatGPT 文案。")
        models=st.session_state.get("models",[])
        if models:
            model=st.selectbox("本機模型",models)
            if st.button("生成腳本"):
                try:
                    with st.spinner("本機模型生成中"):
                        st.session_state["script"]=draft_script(topic,model,seconds)
                except Exception as e: st.error(str(e))
        else: st.caption("未設定模型時可直接輸入或匯入 ChatGPT 文案，無須付費 API。")
    for k,v in DEFAULTS.items():
        if k not in st.session_state: st.session_state[k]=v
    script=st.text_area("影片腳本",key="script",height=160,max_chars=2000)
    st.caption(f"目前旁白字數（中文及英數，不計標點）：{count(script or '')}；15 / 30 / 60 秒為估計，實際依配音而定。")
    st.subheader("素材")
    files=st.file_uploader("本機照片／影片（最多 12 個，合計 150 MiB）",type=["jpg","jpeg","png","webp","mp4","mov","avi","mkv"],accept_multiple_files=True)
    with st.expander("免費影片素材搜尋（選用）"):
        provider=st.selectbox("素材網站",["Pexels","Pixabay"])
        key=st.text_input("免費 API Key（僅本機工作階段）",type="password",key="stock_key_"+provider)
        st.markdown("[Pexels 免費金鑰](https://www.pexels.com/api/) · [Pixabay 免費金鑰](https://pixabay.com/api/docs/)")
        query=st.text_input("搜尋關鍵字",max_chars=100)
        st.caption("Pexels 若暫停發放新金鑰，可改用 Pixabay 或本機素材。使用前確認素材授權；搜尋詞會傳送到所選網站。")
        manual,auto=st.columns(2)
        if manual.button("搜尋素材"):
            try:
                st.session_state["stock_rows"]=stock_search(provider,key,query); st.session_state["stock_provider"]=provider; st.session_state["auto_matched"]=False
            except Exception as e: st.error(str(e));st.session_state["stock_rows"]=[]
        if auto.button("依腳本自動配對素材",disabled=not bool(script and key)):
            try:
                st.session_state["stock_rows"]=match_stock(provider,key,script); st.session_state["stock_provider"]=provider; st.session_state["auto_matched"]=True
                st.caption("配對關鍵字："+ " / ".join(queries_for(script)))
            except Exception as e: st.error(str(e));st.session_state["stock_rows"]=[]
        st.caption("自動配對先篩選主題與標籤，排除土方、採礦等素材；產品主題找不到合格標籤時不以一般工程替代。請預覽並手動選取，公開素材不是翔越實拍。")
        rows=st.session_state.get("stock_rows",[]) if st.session_state.get("stock_provider")==provider else []
        selected=[]
        for i,row in enumerate(rows):
            st.write(f'{row["credit"]}｜{row["size"]}')
            if row.get("matched_query"): st.caption("配對關鍵字："+row["matched_query"]+"｜標籤："+str(row.get("tags",""))+"｜尚待人工確認")
            if row.get("page"): st.write(row["page"])
            if st.checkbox("納入此素材",value=False,key=f'stock_{provider}_{i}_{row["id"]}'): selected.append(row)
    left,right=st.columns(2)
    with left:
        st.subheader("剪輯與品牌")
        st.selectbox("畫面比例",CHOICES["aspect"],key="aspect")
        st.selectbox("轉場",CHOICES["transition"],key="transition",format_func=lambda x:{"none":"無","fade-in":"淡入","fade-out":"淡出","slide-in":"滑入","slide-out":"滑出","zoom-in":"縮放進入","zoom-out":"縮放離開"}[x])
        st.selectbox("圖片運鏡",CHOICES["motion"],key="motion",format_func=lambda x:{"zoom":"動態縮放","static":"靜態"}[x])
        st.selectbox("產品照片進階運鏡",CHOICES["product_motion"],key="product_motion",format_func=lambda x:{"standard":"原版運鏡","push_in":"緩慢推近","pull_out":"緩慢拉遠","pan_left":"由右向左平移","pan_right":"由左向右平移"}[x])
        st.selectbox("畫面適配",CHOICES["fit"],key="fit",format_func=lambda x:{"cover":"填滿裁切","contain":"完整保留"}[x])
        st.slider("單素材最長秒數",2,15,key="clip_duration")
        st.slider("影片速度",0.5,2.0,key="clip_speed",step=0.1)
        st.selectbox("品牌片頭",CHOICES["brand"],key="brand",format_func=lambda x:{"none":"無","sy":"翔越｜科技防災美學"}[x])
        st.selectbox("翔越企業模板",CHOICES["brand_style"],key="brand_style",format_func=lambda x:{"technology":"科技防災美學","fire":"防火捲門","flood":"防水閘門"}[x])
        st.selectbox("企業視覺樣式",CHOICES["brand_visual"],key="brand_visual",format_func=lambda x:{"classic":"經典科技藍","premium":"進階科技光暈","animated":"動態光影片頭"}[x])
        st.text_input("影片標題（最多30字）",key="title",max_chars=30)
        st.checkbox("加入 2 秒翔越品牌片尾（需啟用品牌片頭）",key="brand_outro")
    with right:
        st.subheader("配音、字幕、音樂")
        st.checkbox("啟用免費 Edge TTS 中文配音與字幕",key="voice")
        st.selectbox("音色",CHOICES["voice_type"],key="voice_type",format_func=lambda x:{"female":"曉臻女聲","female2":"曉雨女聲","male":"雲哲男聲（台灣；需重新實測）","male_cn":"雲希男聲（普通話；先前已通過）"}[x])
        st.slider("語速",0.7,1.3,key="voice_rate",step=0.1)
        st.selectbox("字幕方式",CHOICES["subtitle_mode"],key="subtitle_mode",format_func=lambda x:{"sentence":"逐句","word_by_word":"逐詞"}[x])
        st.selectbox("字幕動畫",CHOICES["subtitle_animation"],key="subtitle_animation",format_func=lambda x:{"none":"無","pop_spring":"彈跳入場"}[x])
        st.selectbox("字幕位置",CHOICES["subtitle_position"],key="subtitle_position",format_func=lambda x:{"top":"上方","center":"中央","bottom":"底部","two_thirds_bottom":"約下方三分之一","safe_bottom":"下方安全區（80%）"}[x])
        st.slider("字幕字級",32,90,key="font_size")
        music=st.file_uploader("自行提供合法授權音樂（選用，25 MiB）",type=["mp3","wav","m4a","aac","flac","ogg"])
        st.slider("音樂音量",0.0,0.5,key="bgm_volume",step=0.05)
    narration=st.file_uploader("本人錄製或有權使用的旁白音檔（選用，25 MiB）",type=["mp3","wav","m4a","aac","flac","ogg"],key="own_narration")
    if narration:
        st.audio(narration)
        st.info("使用本機錄音取代 Edge TTS，無須上傳錄音至語音平台。目前錄音模式不自動產生字幕，原 AI 配音及字幕功能保留。")
        own_voice_ok=st.checkbox("我確認錄音為本人聲音或已獲授權，並同意在本機製作")
    else:
        own_voice_ok=True
        if not st.session_state["voice"]: st.caption("未啟用配音時不產生自動字幕。")
    with st.expander("匯出 ChatGPT 相容影片任務"):
        exported=json.dumps({**{k:st.session_state[k] for k in DEFAULTS},"script":script},ensure_ascii=False,indent=2)
        st.code(exported,language="json")
        st.download_button("下載任務 JSON",data=exported,file_name="mpt-task.json",mime="application/json",disabled=not bool(script))
    approved=st.checkbox("我已確認腳本、素材與音樂授權、外部服務使用及設定")
    if st.button("開始製作影片",type="primary",disabled=not (approved and own_voice_ok)):
        st.session_state.pop("video_path",None)
        try:
            q=parse_job(json.dumps({**{k:st.session_state[k] for k in DEFAULTS},"script":script},ensure_ascii=False))
            if len(files)+len(selected)>12 or not files and not selected:
                raise ValueError("請選擇 1–12 個素材")
            if sum(f.size for f in files)>MAX_BYTES or (music and music.size>25*1024*1024) or (narration and narration.size>25*1024*1024):
                raise ValueError("素材或音樂超出容量限制")
            HISTORY.mkdir(parents=True,exist_ok=True)
            with FileLock(str(HISTORY/".render.lock"),timeout=0):
                with st.spinner("本機處理中"):
                    assets=[(f.name,f.getvalue()) for f in files]
                    for row in selected:
                        assets.append(download_stock(row,limit=min(45*1024*1024,MAX_BYTES-sum(len(x[1]) for x in assets))))
                    bar=st.progress(0,text="準備影片")
                    status=st.empty()
                    def report(phase,fraction,elapsed,eta):
                        bar.progress(float(fraction or 0),text=phase)
                        status.caption(f"已耗時 {elapsed:.0f} 秒｜"+(f"歷史估計剩餘 {eta} 秒" if eta is not None else "剩餘時間：樣本不足或超出估計"))
                    result=run_job(q,assets,(music.name,music.getvalue()) if music else None,progress=report,narration=(narration.name,narration.getvalue()) if narration else None)
            st.session_state["video_path"]=str(result)
            st.success("成品已輸出")
        except Timeout: st.error("本機已有影片生成任務")
        except Exception as e: st.error(str(e))
    if st.session_state.get("video_path"):
        result=Path(st.session_state["video_path"])
        if result.is_file():
            st.video(str(result))
            st.code(str(result),language=None)
            if st.button("開啟成品資料夾") and os.name=="nt": os.startfile(str(result.parent))
with archive:
    rows=history()
    st.caption(f"本機已完成影片：{len(rows)} 部")
    if rows:
        i=st.selectbox("選擇成品",range(len(rows)),format_func=lambda i:f'{rows[i][0]["created"]}｜{rows[i][0]["title"]}')
        meta,video=rows[i]
        st.video(str(video))
        st.code(str(video),language=None)
        if st.button("開啟歷史成品位置") and os.name=="nt": os.startfile(str(video.parent))
    else: st.info("尚無本機成品")

with diagnostics:
    from chatgpt_live_acceptance import verify_stock
    from chatgpt_stage4_live import combined_test,verify_match
    from chatgpt_v4_offline_voice import offline_male
    from chatgpt_v4_voice_readiness import readiness
    from chatgpt_stage4_job import BASE
    if st.button("GPT-SoVITS 本機硬體評估（不安裝模型）"):
        st.json(readiness(BASE))
        st.caption("只讀取硬體資訊；模型版本、授權、台灣口音與實際音色仍需獨立驗收。")
    from chatgpt_stage4_ai import LOCAL_MODEL
    from chatgpt_stage4_voice import diagnose_male
    if st.button("診斷台灣中文男聲（免費 Edge TTS）"):
        st.json(diagnose_male())
    if st.button("檢查 Windows 離線台灣男聲（不安裝新軟體）"):
        report,wav=offline_male()
        st.json(report)
        if wav:
            st.audio(wav,format="audio/wav")
            st.caption("僅代表離線語音樣本通過；尚未接入影片字幕管線。")
        else:
            st.info("若未安裝符合條件的台灣男聲，仍可使用已驗收的女聲或普通話男聲。")
    st.caption("語音服務無音訊時保留未通過狀態，普通話備選不等同台灣男聲。")
    st.subheader("免費服務實際驗收")
    st.caption("下方整合驗收使用第四階段字數控制與主題配對。逐一驗證素材搜尋、下載及解碼，再進行整部影片驗收。")
    st.caption("使用非機密測試文案及公開素材。金鑰僅保留於目前本機工作階段，不寫入 GitHub 或驗收紀錄。")
    if st.button("驗收 Ollama 本機腳本"):
        try:
            script_test=draft_script("建築安全與日常維護",LOCAL_MODEL,15); st.success("本機 AI 腳本生成成功"); st.write(script_test)
        except Exception: st.error("Ollama 未通過，請確認本機模型與服務")
    st.info("素材 API 為選用：有任一免費金鑰即可測試該來源；兩者皆不可用時，以本機合成示範圖驗收影片流程，不代表素材 API 通過。")
    pk=st.text_input("Pexels 免費 API Key（選用）",type="password",key="verify_pexels")
    bk=st.text_input("Pixabay 免費 API Key（選用）",type="password",key="verify_pixabay")
    for provider,key in (("Pexels",pk),("Pixabay",bk)):
        if st.button("驗收 "+provider,disabled=not key):
            try:
                _,report=verify_stock(provider,key)
                st.success(provider+"：搜尋、下載及影片解碼通過");st.json(report)
            except Exception: st.error(provider+" 未通過，請確認金鑰、免費額度、連線或下載來源")
    match_topic=st.selectbox("智慧配對驗收主題",["防火捲門","防水閘門","建築防護"])
    if st.button("實測 Pixabay 智慧配對（建築防護）",disabled=not bk):
        try:
            report,video_bytes=verify_match("Pixabay",bk,match_topic)
            st.success("智慧配對、下載及影片解碼通過")
            st.json(report)
            st.video(video_bytes)
            st.caption("請人工確認素材主題相關性；此為網路公開素材，不是翔越實拍。")
        except Exception:
            st.error("智慧配對未通過或沒有符合主題的素材；請使用公司實拍照片，不自動放寬產品主題。")
    agree=st.checkbox("我同意使用公開測試素材及免費 Edge TTS 進行完整影片驗收，並確認素材授權")
    if st.button("整合驗收：AI 腳本＋可用素材＋配音字幕＋品牌片尾",disabled=not agree):
        try:
            HISTORY.mkdir(parents=True,exist_ok=True)
            with FileLock(str(HISTORY/".render.lock"),timeout=0):
                with st.spinner("正在驗收實際服務及本機影片引擎"):
                    bar=st.progress(0,text="生成腳本及配對素材")
                    status=st.empty()
                    def integration_progress(phase,fraction,elapsed,eta):
                        bar.progress(float(fraction or 0),text=phase)
                        status.caption(f"影片引擎已耗時 {elapsed:.0f} 秒｜"+(f"歷史估計剩餘 {eta} 秒" if eta is not None else "剩餘時間：尚無可靠估計"))
                    result,reports=combined_test(pk,bk,progress=integration_progress)
            st.success("整合影片已生成"); st.json(reports); st.video(str(result)); st.code(str(result),language=None)
            if any(row["status"] in ("skipped","failed") for row in reports):
                st.warning("部分素材 API 尚未通過；本次成功僅代表所使用來源與影片流程。")
        except Exception: st.error("完整驗收尚未通過，請先分別驗收各項服務並查看本機 live-acceptance 紀錄")

with advanced_tab:
    from chatgpt_v4_advanced_ui import advanced
    from chatgpt_stage4_job import BASE
    advanced(BASE,script,history)
