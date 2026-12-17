# ChatGPT / Codex 本機影片串接

本分支保留官方核心程式不變，新增 `scripts/chatgpt_local_video.py`。
用途：由具有本機終端權限的 AI Agent 產生 UTF-8 腳本，使用使用者自行提供且有權使用的素材，在本機生成影片。

## 本機執行

需安裝 uv，並使用 Python 3.11。從本分支的工作目錄執行：

```powershell
uv sync --frozen --python 3.11
uv run --frozen python scripts/chatgpt_local_video.py --script-file "C:\Videos\script.txt" --material "C:\Videos\photo.jpg" --check
uv run --frozen python scripts/chatgpt_local_video.py --script-file "C:\Videos\script.txt" --material "C:\Videos\photo.jpg"
```

可重複使用 --material 指定多個素材，--aspect 選擇 9:16、16:9 或 1:1。
預設使用台灣中文 Edge TTS，需網路連線；--silent 停用配音及字幕。預設關閉背景音樂以避免版權問題。使用現成腳本與本機素材，無需付費文案模型或付費影片素材 API。
首次執行 uv 可能下載 Python 和依賴；影片渲染使用本機資源。

## 安全與驗收

- 此 GitHub fork 為公開專案，不可提交公司照片、影片、腳本、金鑰、config.toml 或生成成品。
- 不開放公共 API、不發布至社群、不啟動 GitHub Actions、不使用 Render。
- --check 只驗證檔案、uv 與入口是否存在，不能證明影片生成成功。
- 真正驗收：以非機密測試素材生成 MP4，確認畫面、配音、字幕、長度、非空檔案及播放正常。
- ChatGPT 網頁的 GitHub 連線可操作原始碼，但不能直接啟動使用者電腦的終端；需要具備本機終端權限的 Codex 或其他 Agent。

## 自動驗收（新增）

```powershell
uv sync --frozen --python 3.11
uv run --frozen --python 3.11 python scripts/chatgpt_smoke_test.py
```

自動建立非機密測試素材與腳本、執行輸入檢查、實際呼叫 MoneyPrinterTurbo CLI 靜音渲染，並以 MoviePy 讀取新生成的 MP4 檔案、畫面、長度和尺寸。最後輸出 JSON 結果；只有 status=passed 才表示本機靜音渲染驗收成功。請勿同時執行其他影片生成任務。配音與字幕需另行驗收。

## Windows 一鍵安裝與驗收

在 Windows PowerShell 執行 `scripts/install_windows_local.ps1`（可先閱讀程式）。自動檢查 Git、uv、安裝鎖定依賴，使用獨立 MPT_HOME 執行靜音與 Edge TTS 兩階段測試，檢查 1080×1920、影片解碼、非靜音音軌與 SRT 時間碼。輸出位於 `%LOCALAPPDATA%/MPT-ChatGPT/acceptance-*`，含 acceptance.log。最終仍需人工播放確認字幕是否正確呈現及旁白品質。本機測試尚未由 ChatGPT 實際執行。

## Windows 繁體中文 CP950 修復

若 Python 3.11 啟動時在 site.addpackage 發生 UnicodeDecodeError cp950，於呼叫 uv 或 Python 前先在同一 PowerShell 設定 `$env:PYTHONUTF8 = '1'` 及 `$env:PYTHONIOENCODING = 'utf-8'`。安裝程式已內建此設定並檢查 UTF-8 mode，無須變更全系統語系、刪除既有虛擬環境或重新安裝 Python。實際本機複驗結果仍須查閱 acceptance.log。
