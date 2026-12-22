"""Opt-in advanced workbench. Models stay on the user's Windows machine."""
import json
import tempfile
from pathlib import Path
import streamlit as st

def advanced(base,script,history):
    from chatgpt_v4_commons import search_images,download_image
    from chatgpt_v4_storyboard import storyboard,scene_stock,visual_review,local_models,VISION_MODELS
    from chatgpt_v4_voice_profile import create_profile,profiles,synthesize
    from chatgpt_v4_subtitles import transcribe_local,mux_subtitles
    with st.expander("一鍵完整企業影片｜本人聲音 + AI 分鏡 + 品牌特效",expanded=True):
        from chatgpt_v4_integrated import run_integrated,TOPICS
        from chatgpt_stage4_job import HISTORY,MAX_BYTES
        from filelock import FileLock
        st.caption("使用本機已核准素材及本人旁白。自動辨識字幕、分鏡分類、主題影像篩選、動態片頭尾與 GPU 編碼測試；預設永久顯示繁體中文字幕，另保留可切換字幕版。")
        from chatgpt_v4_library import library_files, save_assets, completed
        from chatgpt_stage4_job import EXTS
        from chatgpt_v4_integrated_cli import validate_request
        library=Path(base)/"enterprise-assets"
        finished=Path(base)/"integrated-renders"
        task=st.file_uploader("匯入 ChatGPT 影片任務（JSON）",type=["json"],key="full_task")
        from chatgpt_v4_library import recoverable
        from chatgpt_v4_templates import TEMPLATES
        pasted=st.text_area("或貼上 ChatGPT 任務 JSON",max_chars=20000)
        preset=st.selectbox("翔越宣傳模板",list(TEMPLATES))
        st.caption(TEMPLATES[preset]["shots"])
        drafts={name:raw for _,name,raw in recoverable(finished)}
        draft=st.selectbox("復原未完成任務（請重新選擇素材、聲音及確認權利）",list(drafts),index=None)
        apply_template=st.button("載入模板文案")
        restore=st.button("復原文案與字幕設定",disabled=not draft)
        if st.button("套用任務",disabled=not(task or pasted)) or apply_template or restore:
            try:
                if apply_template:
                    data=TEMPLATES[preset]["task"]
                elif restore:
                    data=json.loads(drafts[draft])
                else:
                    if task and pasted:
                        raise ValueError("請只使用上傳或貼上其中一種方式")
                    if task and task.size>20000:
                        raise ValueError("任務檔過大")
                    data=json.loads(task.getvalue().decode("utf-8-sig") if task else pasted)
                fields=validate_request(data)
                st.session_state.pop("full_output",None)
                st.session_state["full_library"]=[]
                from chatgpt_v4_caption_style import settings
                for key in ("topic","aspect","script"):
                    value=fields[key]
                    st.session_state["full_"+key]=value
                if "encoder_mode" in fields:
                    st.session_state["full_encoder_mode"]=fields["encoder_mode"]
                aliases={"text_color":"color","highlight_color":"highlight","position":"pos",
                         "background":"bg","background_opacity":"opacity","animation":"anim","keywords":"keys"}
                for key,value in settings(fields.get("caption_style")).items():
                    st.session_state["full_caption_"+aliases.get(key,key)]=",".join(value) if key=="keywords" else value
                st.session_state["full_ok"]=False
            except ValueError as exc:
                st.error(str(exc))
        st.caption('任務格式範例 {"topic":"防火捲門","aspect":"9:16","script":"請填入核准文案"}。只在本機解析，請另選素材與旁白。')
        topic_full=st.selectbox("完整影片主題",list(TOPICS),key="full_topic")
        script_full=st.text_area("完整影片文案",value=script or "",max_chars=500,key="full_script")
        full_assets=st.file_uploader("已獲授權的實際照片／影片（1–8份）",type=["jpg","jpeg","png","webp","mp4","mov","avi","mkv"],accept_multiple_files=True,key="full_assets")
        if st.button("確認已獲授權並單獨匯入素材庫",disabled=not full_assets):
            try:
                if len(full_assets)>8 or sum(x.size for x in full_assets)>MAX_BYTES:
                    raise ValueError("最多八份，合計 150 MiB")
                save_assets(library,[(x.name,x.getvalue()) for x in full_assets],EXTS)
                st.success("素材已儲存，製作時同一檔案只需選一次")
            except (OSError,ValueError) as exc:
                st.error(str(exc))
        files=library_files(library,EXTS,45*1024*1024)
        selected=st.multiselect("翔越企業素材庫",list(files),max_selections=8,key="full_library")
        st.caption(str(library))
        remember=st.checkbox("製作時將本次上傳的授權素材保存到本機素材庫")
        cinematic=st.checkbox("照片緩慢推拉與品牌淡入淡出",value=True,key="full_motion")
        voice_mode=st.radio("旁白來源",["本人錄音","GPT-SoVITS 私人聲音參考"],key="full_voice_mode")
        voice_file=None;identity=None
        if voice_mode=="本人錄音":
            voice_file=st.audio_input("直接錄製本人旁白",key="full_mic") or st.file_uploader("本人旁白音檔（1–56秒）",type=["wav","mp3","m4a","aac","flac","ogg"],key="full_voice")
        else:
            own=profiles(base)
            if own:
                idx=st.selectbox("私人聲音設定",range(len(own)),format_func=lambda i:own[i]["name"],key="full_profile")
                identity=own[idx]["id"]
            else: st.info("請先在下方建立私人聲音參考並啟動本機 GPT-SoVITS。")
        aspect_full=st.selectbox("影片比例",["9:16","16:9","1:1"],key="full_aspect")
        encoder_mode=st.selectbox("影片編碼方式",["auto","cpu","gpu"],format_func=lambda x:{"auto":"智慧選擇（依實測紀錄）","cpu":"CPU","gpu":"NVIDIA GPU 優先"}[x],key="full_encoder_mode")
        with st.expander("專業字幕樣式"):
            from chatgpt_v4_caption_style import DEFAULT
            size=st.slider("字幕字級（1080P 基準）",40,84,DEFAULT["size"],key="full_caption_size")
            pos=st.slider("字幕位置（畫面高度 %）",55,90,DEFAULT["position"],key="full_caption_pos")
            col1,col2=st.columns(2)
            with col1: color=st.color_picker("字幕顏色",DEFAULT["text_color"],key="full_caption_color")
            with col2: highlight=st.color_picker("重點字顏色",DEFAULT["highlight_color"],key="full_caption_highlight")
            background=st.checkbox("半透明深色字幕背景",value=True,key="full_caption_bg")
            opacity=st.slider("背景不透明度 %",0,100,72,key="full_caption_opacity")
            anim=st.selectbox("字幕動畫",["fade","none","word"],format_func=lambda x:{"fade":"淡入淡出","none":"靜態","word":"Whisper 詞級同步高亮"}[x],key="full_caption_anim")
            limit=st.slider("每句目標字數",6,16,12,disabled=anim!="word")
            use_script=st.checkbox("依文案校正同音字（限純中文等長且逐字相符達九成）",disabled=anim!="word")
            keys=st.text_input("重點詞（用逗號分隔）",",".join(DEFAULT["keywords"]),key="full_caption_keys")
            caption_style=dict(size=size,position=pos,text_color=color,highlight_color=highlight,background=background,background_opacity=opacity,animation=anim,keywords=[k.strip() for k in keys.replace("，",",").split(",") if k.strip()])
            st.caption("中文採 Whisper 詞級實測時間戳，不保證每個中文字都有獨立時間。")
        if st.checkbox("確認清除本機視覺辨識快取",key="clear_vision_confirm"):
            if st.button("清除視覺快取"):
                try:
                    from chatgpt_v4_vision_cache import clear_cache
                    st.success(f"已清除 {clear_cache(base)} 筆辨識快取")
                except Exception as e: st.error(str(e))
        bench=st.checkbox("額外比較 CPU / GPU 完整剪輯編碼耗時（會多做一次渲染）",key="full_bench")
        ok=st.checkbox("確認素材、旁白均有使用權；允許本機模型自動篩選與合成",key="full_ok")
        if st.button("一鍵生成完整企業影片",disabled=not(ok and script_full.strip() and (full_assets or selected) and (voice_file or identity))):
            st.session_state.pop("full_output",None)
            try:
                if sum(x.size for x in full_assets)+sum(files[k].stat().st_size for k in selected)>MAX_BYTES or len(full_assets)+len(selected)>8 or (voice_file and voice_file.size>25*1024*1024): raise ValueError("素材或旁白超過容量限制")
                HISTORY.mkdir(parents=True,exist_ok=True)
                with FileLock(str(HISTORY/".render.lock"),timeout=0):
                    assets=[(x.name,x.getvalue()) for x in full_assets]
                    if remember:
                        save_assets(library,assets,EXTS)
                    assets.extend((k,files[k].read_bytes()) for k in selected)
                    out,report=run_integrated(script_full,topic_full,assets,cinematic=cinematic,narration=(voice_file.name,voice_file.getvalue()) if voice_file else None,profile_id=identity,aspect=aspect_full,encoder_mode=encoder_mode,benchmark=bench,approved=ok,caption_style=caption_style,word_limit=limit,use_script=use_script)
                st.session_state["full_output"]=(str(out),report)
            except Exception as e: st.error(str(e))
        if st.session_state.get("full_output"):
            out,report=st.session_state["full_output"]
            steps=report["steps"]
            hits=sum(item.get("cache_hit",False) for item in steps["vision"]["reviews"])
            st.success(f"影片已儲存至 {out}")
            st.caption(f"分鏡編碼 {steps['render']['encoder']} ｜ 辨識快取命中 {hits} 份")
            if steps.get("captions",{}).get("fallback"):
                st.warning("詞級時間不完整，本次沿用原始分段。")
            st.video(out)
            st.json(report,expanded=False)
            st.caption("本成品字幕直接顯示於畫面；另保留 final-enterprise-soft.mp4 與 narration.srt。")
    with st.expander("企業影片歷史與成品"):
        st.caption(str(finished))
        movies={f"{dt:%Y-%m-%d %H:%M:%S} ・ {p.parent.name[:8]}":p for dt,p in completed(finished)}
        choice=st.selectbox("選擇已完成影片",list(movies),index=None,placeholder="依製作日期選擇")
        if choice:
            st.video(str(movies[choice]))
            movie=movies[choice]
            st.code(str(movie))
            st.download_button("另存成品",movie.read_bytes(),movie.parent.name+".mp4","video/mp4")
            sub=movie.with_name("narration.srt")
            if sub.is_file() and sub.resolve()==sub and sub.stat().st_size<1000000:
                st.download_button("另存字幕",sub.read_bytes(),movie.parent.name+".srt","application/x-subrip")
    st.divider()
    st.subheader("免費備援素材｜Wikimedia Commons")
    st.caption("不需金鑰；目前支援照片。搜尋詞會傳送公開服務。個別授權、署名及修改條件需自行確認。")
    query=st.selectbox("公開素材關鍵字",["industrial roller shutter","flood barrier","industrial factory","modern architecture"])
    if st.button("搜尋 Commons 免費照片"):
        try: st.session_state["commons_rows"]=search_images(query)
        except Exception as e: st.session_state["commons_rows"]=[];st.error(str(e))
    for i,row in enumerate(st.session_state.get("commons_rows",[])):
        st.write(row["title"]);st.caption(row["license"]+"｜"+row["author"])
        st.write(row["page"]);st.caption(row["license_url"])
        if st.button("下載並驗證圖片",key="commons_dl_"+str(i)):
            try:
                data=download_image(row)
                st.session_state["commons_asset"]=(row,data)
            except Exception as e: st.error(str(e))
    if st.session_state.get("commons_asset"):
        row,data=st.session_state["commons_asset"]
        st.image(data,width=320)
        st.download_button("儲存照片供影片匯入",data,"commons-photo.jpg","image/jpeg")
        st.download_button("儲存素材署名資料",json.dumps({k:v for k,v in row.items() if k!="url"},ensure_ascii=False,indent=2),"commons-credit.json","application/json")
    st.divider()
    st.subheader("AI 分鏡與逐段素材建議")
    duration=st.selectbox("分鏡預計長度",[15,30,60],key="advanced_duration")
    use_ai=st.checkbox("使用已安裝的本機 Qwen 分類",value=True)
    if st.button("依目前腳本規劃分鏡",disabled=not script):
        try:
            st.session_state["scene_plan"]=storyboard(script,duration,use_ai=use_ai)
            st.session_state.pop("scene_matches",None)
        except Exception as e: st.error(str(e))
    scenes=st.session_state.get("scene_plan",[])
    if scenes:
        st.caption("時間為文字比例估計，不是實際錄音對時；分鏡可匯出，尚未強制套用剪輯時間軸。")
        st.dataframe(scenes,hide_index=True)
        st.download_button("下載分鏡 JSON",json.dumps(scenes,ensure_ascii=False,indent=2),"mpt-storyboard.json","application/json")
        selected=st.selectbox("選擇分鏡",range(len(scenes)),format_func=lambda i:f'{i+1}｜{scenes[i]["text"][:30]}')
        key=st.text_input("Pixabay 金鑰（本機工作階段）",type="password",key="scene_stock_key")
        if st.button("搜尋此段素材",disabled=not key):
            try:
                st.session_state["scene_matches"]=scene_stock(scenes[selected],key)
            except Exception as e: st.error(str(e))
        for row in st.session_state.get("scene_matches",[]):
            st.write(row.get("page",""));st.caption(row.get("tags","")+"｜"+row.get("matched_query",""))
        st.caption("公開素材僅供候選，不能作為翔越實際產品或施工紀錄。")
        with st.expander("依分鏡順序製作實際影片"):
            st.caption("每段選擇一個已確認授權的素材。可加入本人旁白；目前依規劃時間輸出，並非自動逐字對時。此獨立引擎使用直切，不改動原 V4 的品牌、轉場及字幕流程。")
            aspect=st.selectbox("分鏡影片比例",["9:16","16:9","1:1"],key="scene_aspect")
            import hashlib
            plan_id=hashlib.sha256(json.dumps(scenes,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:12]
            media=[]
            for i,s in enumerate(scenes):
                f=st.file_uploader(f'第 {i+1} 段｜{s["start"]:.2f}–{s["end"]:.2f} 秒',type=["jpg","jpeg","png","webp","mp4","mov","avi","mkv"],key=f"scene_media_{plan_id}_{i}")
                media.append(f)
            voice=st.file_uploader("分鏡旁白（選用）",type=["wav","mp3","m4a","aac","flac","ogg"],key="scene_voice_"+plan_id)
            approved=st.checkbox("確認分鏡順序、素材及旁白使用權",key="scene_approved_"+plan_id)
            if st.button("一鍵生成分鏡影片",disabled=not(approved and all(media))):
                try:
                    from chatgpt_v4_scene_render import render_scenes
                    from chatgpt_stage4_job import HISTORY,MAX_BYTES
                    from filelock import FileLock
                    if sum(x.size for x in media)>MAX_BYTES or (voice and voice.size>25*1024*1024): raise ValueError("素材容量超過限制")
                    HISTORY.mkdir(parents=True,exist_ok=True)
                    with FileLock(str(HISTORY/".render.lock"),timeout=0):
                        out,report=render_scenes(scenes,[(x.name,x.getvalue()) for x in media],aspect,(voice.name,voice.getvalue()) if voice else None,approved=approved)
                    st.json(report);st.video(str(out))
                except Exception as e: st.error(str(e))
    st.divider()
    st.subheader("本機 AI 影像相關性")
    if st.button("檢查已安裝影像模型"):
        try: st.session_state["vision_models"]=local_models(VISION_MODELS)
        except Exception as e: st.error(str(e))
    models=st.session_state.get("vision_models",[])
    if models:
        model=st.selectbox("本機影像模型",models)
        topic=st.selectbox("評分主題",["防火捲門","防水閘門","建築防護"])
        media=st.file_uploader("待分析照片或影片",type=["jpg","jpeg","png","webp","mp4","mov","mkv"],key="vision_file")
        if st.button("分析實際影格",disabled=not media):
            try:
                if media.size>45*1024*1024: raise ValueError("分析素材上限45 MiB")
                with tempfile.TemporaryDirectory() as d:
                    path=Path(d)/("media"+Path(media.name).suffix.lower());path.write_bytes(media.getvalue())
                    st.json(visual_review(path,model,topic))
            except Exception as e: st.error(str(e))
    else: st.caption("需另行安裝相容的本機視覺模型；現有純文字 Qwen 不可做影像辨識。")
    st.divider()
    st.subheader("本人專屬語音參考｜GPT-SoVITS")
    st.caption("只建立本人聲音參考設定，不代表完成模型訓練。需另行啟動可信本機 GPT-SoVITS v2 API（127.0.0.1:9880）。")
    name=st.text_input("語音設定名稱",max_chars=40)
    transcript=st.text_area("參考錄音逐字稿",max_chars=300)
    ref=st.audio_input("錄製聲音參考（3–10 秒）",key="reference_mic") or st.file_uploader("3–10 秒本人清晰錄音",type=["wav","mp3","m4a","aac","flac","ogg"],key="voice_reference")
    consent=st.checkbox("我是該聲音本人或已獲明確授權",key="voice_profile_consent")
    if st.button("建立私人聲音設定",disabled=not(ref and consent)):
        try:
            record=create_profile(base,name,(ref.name,ref.getvalue()),transcript,consent=consent)
            st.success("本機參考設定已建立（未訓練）")
        except Exception as e: st.error(str(e))
    records=profiles(base)
    if records:
        i=st.selectbox("選擇私人聲音設定",range(len(records)),format_func=lambda i:records[i]["name"])
        st.caption(f"本機參考音長度 {records[i].get('seconds',0):.2f} 秒。未訓練新模型。")
        if st.checkbox("播放所選本機參考音"):
            st.audio(str(Path(base)/"private-voice-profiles"/records[i]["id"]/"reference.wav"))
        text=st.text_area("試讀旁白",max_chars=500)
        approved=st.checkbox("確認有權合成並使用這段聲音")
        if st.button("本機 GPT-SoVITS 合成",disabled=not(text and approved)):
            try:
                audio,info=synthesize(base,records[i]["id"],text,consent=approved)
                st.session_state["sovits_sample"]=audio
                st.json(info)
            except Exception as e: st.error(str(e))
        if st.session_state.get("sovits_sample"):
            audio=st.session_state["sovits_sample"]
            st.audio(audio,format="audio/wav")
            st.download_button("下載旁白（可匯入影片製作）",audio,"own-ai-voice.wav","audio/wav")
    st.divider()
    st.subheader("本人錄音自動字幕")
    st.caption("需事先安裝 faster-whisper 套件與完整本機模型，不會自動下載。可產生 SRT，或對使用同一旁白的影片加上可切換字幕軌。")
    model_dir=st.text_input("本機 Whisper 模型資料夾",value=str(base/"optional-ai"/"whisper-base") if (base/"optional-ai"/"whisper-base").is_dir() else "")
    audio=st.file_uploader("本人旁白音檔",type=["wav","mp3","m4a","aac","flac","ogg"],key="asr_input")
    if st.button("本機辨識字幕",disabled=not(audio and model_dir)):
        try:
            if audio.size>25*1024*1024: raise ValueError("音檔超過25 MiB")
            with tempfile.TemporaryDirectory() as d:
                source=Path(d)/("audio"+Path(audio.name).suffix.lower());source.write_bytes(audio.getvalue())
                srt,_=transcribe_local(source,model_dir)
            st.session_state["advanced_srt"]=srt
            st.session_state["editable_advanced_srt"]=srt
        except Exception as e: st.error(str(e))
    if st.session_state.get("advanced_srt"):
        srt=st.session_state["advanced_srt"]
        st.text_area("核對或修正 SRT",key="editable_advanced_srt",height=200)
        st.download_button("下載對時字幕",st.session_state["editable_advanced_srt"].encode("utf-8"),"narration.srt","application/x-subrip")
        rows=history()
        if rows:
            i=st.selectbox("選擇與旁白時間軸相同的影片",range(len(rows)),format_func=lambda i:rows[i][0]["title"])
            same=st.checkbox("已核對旁白與所選影片的起始時間一致")
            if st.button("加入字幕軌（不重新編碼影音）",disabled=not same):
                try:
                    from uuid import uuid4
                    video=rows[i][1]
                    out=video.with_name("subtitled-"+uuid4().hex[:8]+".mp4")
                    with tempfile.TemporaryDirectory() as d:
                        sub=Path(d)/"narration.srt";sub.write_text(st.session_state["editable_advanced_srt"],encoding="utf-8")
                        mux_subtitles(video,sub,out)
                    st.success(str(out))
                except Exception as e: st.error(str(e))
