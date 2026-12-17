"""Traditional Chinese, localhost-only UI for MoneyPrinterTurbo."""
import json
import os
from pathlib import Path
import sys
import streamlit as st
from filelock import FileLock, Timeout

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chatgpt_local_job import BASE, PRODUCTION, parse_request, run_job

st.set_page_config(page_title="MoneyPrinterTurbo｜本機影片工作室", page_icon="🎬", layout="wide")
st.title("MoneyPrinterTurbo｜本機影片工作室")
st.caption("繁體中文 · Windows 本機運算 · 不使用付費生成 API · 不自動發布")
st.info("選擇本機圖片或影片，輸入 ChatGPT 提供的腳本，確認後即可開始製作。配音會將腳本文字傳送至 Edge TTS；機密內容請關閉配音。")

with st.expander("匯入 ChatGPT 影片任務（選用）"):
    raw = st.text_area("貼上 JSON 任務", placeholder='{"script":"影片旁白文字","aspect":"9:16","voice":false}', key="job_json")
    if st.button("讀取任務（不執行）"):
        try:
            request = parse_request(raw)
            st.session_state["script"] = request["script"]
            st.session_state["aspect"] = request["aspect"]
            st.session_state["voice"] = request["voice"]
            st.success("任務已讀取，請檢查內容並選擇素材。")
        except (ValueError, TypeError) as exc:
            st.error(str(exc))

left, right = st.columns([3, 2])
with left:
    script = st.text_area("影片腳本／中文旁白", height=200, max_chars=2000, key="script")
    files = st.file_uploader("選擇本機照片或影片（1–12 個，總計 150 MiB）",
                            type=["jpg","jpeg","png","webp","mp4","mov","avi","mkv"],
                            accept_multiple_files=True)
with right:
    aspect = st.radio("影片比例", ["9:16","16:9","1:1"], key="aspect", format_func=lambda x: {"9:16":"9:16｜直式短影片","16:9":"16:9｜橫式影片","1:1":"1:1｜方形影片"}[x])
    voice = st.checkbox("啟用台灣中文配音及字幕（Edge TTS）", key="voice")
    approved = st.checkbox("我已確認腳本、素材使用權及配音設定")
    st.caption("背景音樂預設關閉；不會自動上傳至社群平台。")
    start = st.button("開始製作影片", type="primary", disabled=not approved)

if start:
    st.session_state.pop("video_path", None)
    try:
        request = parse_request(json.dumps({"script":script,"aspect":aspect,"voice":voice}, ensure_ascii=False))
        if not files or len(files) > 12 or sum(f.size for f in files) > 150*1024*1024:
            raise ValueError("請選擇 1–12 個素材，總計不超過 150 MiB")
        PRODUCTION.mkdir(parents=True, exist_ok=True)
        with FileLock(str(PRODUCTION / ".render.lock"), timeout=0):
            with st.spinner("本機正在生成影片，完成後將顯示成品。"):
                result = run_job(request, [(f.name, f.getvalue()) for f in files])
        st.session_state["video_path"] = str(result)
        st.success("影片已生成")
    except Timeout:
        st.error("已有本機影片任務執行中，請勿重複啟動。")
    except Exception as exc:
        st.error(str(exc))

if st.session_state.get("video_path"):
    result = Path(st.session_state["video_path"])
    if result.is_file():
        st.subheader("影片成品")
        st.video(str(result))
        st.code(str(result), language=None)
        if st.button("開啟本機成品資料夾"):
            if os.name == "nt":
                os.startfile(str(result.parent))
