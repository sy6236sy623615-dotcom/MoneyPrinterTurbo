# PRO V5 本機影像工作室

使用原 V4 Windows 安裝目錄，在專案根目錄執行 scripts/start_windows_v5.cmd。工作室只監聽 127.0.0.1 的 18647 埠，V4 保留原入口。必須已有 V4 執行環境、Whisper、Ollama 文字與視覺模型。AI 景深另需 onnxruntime 與 [Depth Anything V2 Small ONNX](https://huggingface.co/onnx-community/depth-anything-v2-small/blob/main/onnx/model.onnx)，放入 storage/v5/depth.onnx。程式檢查固定雜湊，缺少模型時使用動態縮放。

## 操作

- 先確認測試模式。示範任務需要本機 V4 已校字測試聲音與捲門示意圖，支援 15、30、60 秒。素材沒有隨程式發布。
- 使用正式本機資料時關閉測試模式，輸入主題、片長、比例、風格，選擇有權使用的影音。上傳旁白須附逐字稿。個人參考音色需先錄製 3–10 秒、確認同意、並啟動已核准的 GPT-SoVITS v2 本機服務。未訓練新模型。
- 素材庫保存於專案上一層的 enterprise-assets，私人音色在 private-voice-profiles。外部候選僅放在 storage/v5/review，逐項檢查作者、授權、商標及肖像後才能匯入。公開搜尋不會傳送任務文案。
- 影片和紀錄保存在 storage/v5/jobs。製作中可以在下一階段暫停，續跑會繼續目前工作。若程序已結束，從任務與成品重新執行，會重用快取。允許一次自動重試，改採 CPU 與保守運鏡。輸出前請核對字詞、人聲、產品真實性及權利。
- 成品同時保留硬字幕 MP4、軟字幕 MP4、SRT、詞級時間、分鏡及診斷記錄。技術檢查不保證逐字發音或肉眼品質。純本機快取可能含私人聲音或其他敏感素材，勿提交到版本庫。

## 本機終端整合

可由已獲准操作本機的 ChatGPT 工作階段呼叫。每個階段輸出進度，最後顯示影片路徑。沒有公網端點，指令文字不能授予使用權。

~~~powershell
$py = '..\venv-runtime-noeditable\Scripts\python.exe'
& $py -X utf8 scripts/chatgpt_v5_engine.py --demo '防火捲門 15秒 直式'
& $py -X utf8 scripts/chatgpt_v5_engine.py --help
~~~

正式模式使用 --prompt、--asset、--audio 和 --script，或選擇 --profile。只有確認全部權利後才傳入 --approve。請勿把機密資訊放入命令列，改用本機工作室。可用 --job 加上已建立的 32 位任務識別碼續作。
