# ChatGPT / Codex Windows 本機影片串接

本分支保留官方核心程式，新增本機影片入口、驗收程式及 Windows 安裝程式。使用自備 UTF-8 腳本及本機素材，不使用付費文案或素材 API，不自動發布或上傳成品。

## Windows 安裝與驗收

使用最新版 scripts/install_windows_local.ps1。程式會檢查 Git、uv，更新本分支，透過 uv 安裝鎖定的 Python 3.11 依賴，並執行靜音及 Edge TTS 兩階段測試。

CP950 修正：不再使用 source/.venv 或 editable project 安裝。新版使用 %LOCALAPPDATA%/MPT-ChatGPT/venv-runtime-noeditable，直接以該環境的 Python -X utf8 執行，不再呼叫 uv run。舊環境及 uv 快取保留。

測試輸出位於 %LOCALAPPDATA%/MPT-ChatGPT/acceptance-*，包含 acceptance.log、MP4、字幕等。只有兩階段均通過才輸出 PASS；仍需人工播放確認字幕畫面及旁白品質。

## 驗收後的本機影片生成

在 PowerShell 執行（替換自己的素材、腳本路徑）：

```powershell
$base = Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$python = Join-Path $base 'venv-runtime-noeditable/Scripts/python.exe'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:MPT_HOME = Join-Path $base 'production'
Set-Location (Join-Path $base 'source')
& $python -X utf8 scripts/chatgpt_local_video.py --script-file 'C:/Videos/script.txt' --material 'C:/Videos/photo.jpg'
```

可重複使用 --material 指定多個素材，--aspect 支援 9:16、16:9、1:1。使用 --check 只檢查輸入，不代表影片成功；--silent 停用配音與字幕。預設無背景音樂以避免版權問題。Edge TTS 為免費線上語音，需網路且會將旁白文字送往語音服務；請勿傳送機密內容。

不要使用舊版 uv run 指令，避免重建有 CP950 問題的 editable 環境。此 fork 是公開專案，禁止提交公司資料、腳本、素材、config.toml、API 金鑰及成品。所有生成資料保存在本機 production/storage/tasks 下。

不使用 Render、GitHub Actions，不修改其他專案。ChatGPT 的 GitHub 連線只能操作原始碼，不能直接啟動 Windows 或讀取本機日誌；須在 Windows 執行，並提供真實驗收紀錄。

## 第二階段：繁體中文本機工作室

執行 scripts/install_windows_stage2.ps1。此程式沿用第一階段的 Python 環境，不重裝依賴；更新既有分支、確認依賴、建立桌面 MoneyPrinterTurbo.lnk，並以兩張自行產生的圖卡完成實際 MP4、Edge TTS 和 SRT 驗收。結果在 %LOCALAPPDATA%/MPT-ChatGPT/stage2-acceptance，安裝紀錄為 stage2-*.log。

桌面捷徑使用 Streamlit，僅綁定 127.0.0.1:8503、保留 XSRF 保護、關閉使用統計。無公網 API、無遠端命令執行、不自動對外傳輸素材。選擇素材、檢查文字、勾選確認後才執行。配音選項預設關閉，啟用時旁白文字會傳送 Edge TTS，請勿使用機密內容。

ChatGPT 任務可以貼入下列 JSON（並非自動遠端執行）：

```json
{"script":"建築防護，從專業設計開始。","aspect":"9:16","voice":true}
```

只接受 script、aspect、voice 三個欄位，不接受檔案路徑、命令或外部網址參數。素材由使用者在本機選取，最多 12 個、總計 150 MiB；本機任務獨立儲存於 production/jobs。輸入不會寫入 GitHub。瀏覽器版 ChatGPT 不具備 Windows 終端權限，仍需本機確認及啟動；終端型 Agent 可使用既有 CLI，不能宣稱網頁版已可直接控制 Windows。

驗收需同時看到 Stage 2 PASS、試片可播放及桌面介面正常顯示。此階段尚未在使用者 Windows 實機執行。

## 第三階段：MoneyPrinterTurbo PRO

執行 scripts/install_windows_stage3.ps1，沿用已驗收的 Windows Python 3.11 環境、不重新安裝依賴。先執行自動驗收，成功後新增獨立 MoneyPrinterTurbo PRO.lnk 捷徑，綁定 127.0.0.1:8504。第二階段 8503 捷徑保留。

新增功能：本機 Ollama 模型腳本生成（須先安裝 Ollama 及模型，不自動下載）；Pexels/Pixabay 免費素材搜尋（需自行申請免費 API Key，不儲存金鑰）；本機照片與影片；轉場、動態縮放及播放速度；三種台灣中文 Edge TTS 音色與語速；逐句/逐詞字幕、彈跳動畫與位置；自備合法授權音樂及音量；翔越文字品牌片頭；本機影片歷史、播放與檔案位置。未提供官方 LOGO，品牌模板以公司名稱與科技藍呈現。品牌圖卡與產品實拍內容需分開，不代表 AI 生成真實產品畫面。

ChatGPT JSON 任務可保留舊版三欄位，也可加入白名單剪輯設定，例如：

```json
{"script":"建築防護，從專業設計開始。","aspect":"9:16","voice":true,"voice_type":"male","transition":"fade-in","motion":"zoom","subtitle_mode":"word_by_word","subtitle_animation":"pop_spring","brand":"sy","title":"防火捲門"}
``

匯入僅修改介面設定，不執行。素材、音樂及外部搜尋由使用者本機確認。禁止任意命令、檔案路徑、外部網址欄位；不開放公網服務。歷史及素材保存在本機 production/jobs，驗收位於 stage3-acceptance。驗收包含 UI 初始渲染、輸入負向測試、品牌圖卡與兩張合成圖片、男聲、轉場、動態字幕、原創測試音及 MP4 解碼。視覺轉場、字幕效果、旁白聽感、音樂混音須人工播放檢查。Ollama 與兩個素材供應商的真實 API 驗收另需現有模型/金鑰；未實測前不得標記通過。免費服務可能有額度、條款或可用性限制，不自動切換付費服務。

## PRO 免費服務及品牌更新

執行 scripts/update_windows_pro_services.ps1，沿用現有 Python 環境；檢查 RAM 與磁碟、安裝或重用 Ollama，下載或重用本機 Qwen2.5:1.5b 模型（會使用網路及磁碟空間），只允許指定本機模型，不切換雲端付費模型。若 Ollama 失敗標記 OLLAMA_PENDING，仍執行影片基礎驗收。字幕新增 80% 安全區、深色背景與品牌文字避讓，選用品牌片尾會額外合成兩秒圖卡。保留台灣男聲及獨立語音目錄、音軌測試，新增中國普通話男聲明確標示為備選，並不代表台灣男聲已修復。

PRO 的「串接驗收」頁面可直接輸入兩個免費素材金鑰（不提交 GitHub、不在日誌輸出金鑰），分別真實搜尋、下載及解碼，或在確認素材授權後執行 Ollama＋兩種素材＋Edge TTS＋品牌片尾整合影片。金鑰需由使用者從官方網站取得；不擅自註冊、使用付費額度或公開私人資料。ChatGPT 任務匯入/匯出 JSON 不等於網頁版直接控制 Windows，仍需本機確認。此次修改需在 Windows 真實執行後才可驗收。

### 素材 API 選用與無金鑰模式

依使用者提供的 Pexels 申請畫面，新金鑰目前暫停發放。保留既有金鑰支援，但不要求 Pexels；Pixabay 亦為選用。整合驗收對各供應商分別記錄 passed / failed / skipped，僅在沒有任何成功的外部素材時使用本機合成示範圖。影片成功不代表未測試的 API 通過。不繞過網站 API 權限；使用者也可在一般影片製作頁面匯入合法下載的本機素材。上述修改仍需在 Windows 複驗。

## 第四階段 V4（保留原 PRO）

使用 scripts/install_windows_stage4.ps1 更新既有分支，沿用現有 Python/FFmpeg/Ollama 環境，不增加付費服務。先執行語法、介面、運鏡、品牌及本機 CLI 影片驗收，成功後新增獨立 MoneyPrinterTurbo PRO V4.lnk，綁定 127.0.0.1:8505，黑金主題；原 8504 及 8503 入口保留。記錄為 stage4-*.log。

- 本機 AI：15/30/60 秒對應中文及英數 35–50 / 70–100 / 140–200 字（不計標點），Windows NLS 繁體轉換、台灣用語替換、格式檢查、最多三次生成；不符合則回報失敗而非截斷。字數不是精準配音秒數，文案內容仍需人工核對。
- 素材配對：由腳本主題對照最多三組英文關鍵字，搜尋合法來源、去重與推薦，並由使用者確認。這是主題關鍵字配對，並非影像辨識或語義相似度模型；不將私人完整腳本傳送素材平台。
- 翔越科技、防火捲門、防水閘門三種文字片頭模板及原有片尾；沒有官方 LOGO 檔案，不擅自生成公司 LOGO 或工程認證。
- 進階照片運鏡：FFmpeg 推近、拉遠及左右平移，使用畫布與裁切控制，不拉伸畫面。開發環境已驗證四種 540×960 運鏡測試的實際編碼及前後影格差異；仍須 Windows 完整影片測試。
- 進度：素材處理與 CLI 日誌階段、已耗時；至少三筆類似歷史完成任務才以中位數估計剩餘時間，不保證完成時間。進度為階段估計，非逐幀精確百分比。
- 台灣男聲：保留雲哲原始音色，獨立測試多段文字與三種語速。外部服務若無音訊不算修復，不將普通話音色當台灣男聲。
- V4 串接驗收：本機 Ollama 字數合格後，依主題搜尋可用素材 API，逐檔下載與解碼，生成配音、字幕、品牌片尾及 MP4；保存 source-credits.json（不含金鑰）。Pexels 可略過，Pixabay 仍需本機輸入既有免費金鑰。若無可用素材改用合成圖並明確標記。

### 本機終端 Agent 呼叫方式

以使用者確認的 JSON 檔及本機素材路徑呼叫；--approve 表示已確認素材權利與外部配音服務使用。禁止 JSON 內嵌命令、URL 或任意檔案操作。不建立遠端控制服務或公開隧道。網頁版 ChatGPT 沒有本機 Windows 終端權限，仍須由本機 Agent 或使用者啟動，不能宣稱已完成網頁版直接控制。

```powershell
$base = Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$python = Join-Path $base 'venv-runtime-noeditable/Scripts/python.exe'
Set-Location (Join-Path $base 'source')
& $python -X utf8 scripts/chatgpt_stage4_cli.py --request 'C:/Videos/request.json' --material 'C:/Videos/photo.jpg' --approve
```

JSON 範例：

```json
{"script":"以專業工藝，打造更安全的建築環境。","aspect":"9:16","voice":true,"brand":"sy","brand_style":"fire","brand_outro":true,"product_motion":"push_in"}
```

V4 的 Windows 驗收仍未執行；不可將 GitHub 提交、模擬素材配對或開發環境的 FFmpeg 測試視為完整實機驗收。

### V4 維護更新
執行 scripts/update_windows_v4_maintenance.ps1，保留所有既有運算環境與 8505 工作室。片尾改用 FFmpeg 連續解碼接合，有限長度音軌補白，完整輸出解碼及兩秒片尾長度檢查後才取代原始成品。開發環境已以有聲／無聲合成試片測試同樣參數，Windows 仍需複驗。驗收另含 UI 產品模板按鈕實際操作、完整有聲試片與 Windows SAPI 離線 zh-TW 男聲檢查；如無已安裝的符合條件男聲，標記 unavailable，不自動安裝，不將其他口音視為台灣音色。離線語音目前為樣本驗證，尚未接入影片字幕管線。已通過的 Edge TTS 女聲及普通話男聲保留。
新增「實測 Pixabay 智慧配對」可用既有金鑰於本機搜尋、下載、解碼及預覽素材；主題相關性須人工確認。新增翔越產品快製模板及 JSON 任務檔匯入、匯出；桌面 MPT V4 - Run ChatGPT Task 捷徑可選擇任務檔、本機素材並確認後自動執行 CLI。不開放公網或監看私人檔案；網頁 ChatGPT 無法自行啟動使用者 Windows。實際產品影片必須使用使用者提供的公司實拍素材，不以測試圖或網路素材冒充。金鑰不提交 GitHub。維護版 Windows 測試尚未執行。

### V4 智慧素材與效能升級
執行 scripts/update_windows_v4_upgrade.ps1；保留原 V4 8505 及所有舊入口，不重新安裝 Python 或模型。已取得的 Pixabay 金鑰只在本機隱藏輸入，真實測試在 transcript 結束後執行，無金鑰可以略過。產品搜尋限定捲門或閘門相關英文關鍵字及標籤，排除 excavator、quarry 等；找不到符合標籤的素材就回報無結果。標籤不是畫面辨識或產品認證；公開素材須人工確認，不冒充翔越實拍。Pexels 產品搜尋沒有可靠標籤時可能無結果；手動搜尋仍保留。
照片運鏡新增緩入緩出及 512 MiB 本機快取，以照片內容雜湊及運鏡參數重用，採用最近使用時間淘汰舊快取。無法推論全片加速比例，首次運鏡仍需編碼。另有進階科技光暈靜態片頭／片尾樣式，保留經典版；沒有正式 LOGO 素材，不擅自設計或宣稱實品畫面。估時僅採至少三筆同引擎、相似文案、相同素材數量、剪輯設定、快取命中數及音樂模式的成功紀錄；將預估與實際絕對誤差寫入本機 job.json，未累積資料前不顯示倒數，錄音模式暫不估算。
本人或有權使用的錄音可上傳到本機 V4 介面，使用原 CLI custom audio 而非 Edge TTS。音檔限 25 MiB、10 分鐘且需有有效聲音；目前此模式不自動對時字幕，不會下載 Whisper，原有 AI 配音與字幕不變。測試使用合成音調，只驗證音訊管線，不代表真人聲或聲音克隆已通過。GPT-SoVITS 目前只做讀取 RAM、GPU、磁碟硬體診斷與研究；應另建隔離環境、核對程式及權重授權、取得本人授權錄音後，先驗證台灣口音與音色，再評估訓練或參考音訊推論。不擅自安裝、下載模型或新增費用。
本機捷徑預設完整影片解碼驗收，支援明確傳入 JSON 檔案路徑，仍需確認本機素材、權利與任務。不建立跨網路控制服務，不宣稱網頁版 ChatGPT 能直接操控 Windows。開發環境單張 2 秒 540×960 推近測試，冷快取 0.5541 秒、熱快取 0.0005 秒、位元一致、完整解碼及影格變化通過；此為單次小樣本、非整部影片基準。Windows 新版測試與真實 API、本人旁白、估時準確度尚待驗收。
