# 硬體與雲端規格說明：純雲端 Google Flow 版

本版本把所有 **圖片（定妝／首幀／封面）、影片與聲音（對白／旁白／音效）** 全部交給雲端 **Google Flow**（`https://flow.google.com/`），**已全面暫停本機 ComfyUI 與本機 AI 配音／換聲工具**。本機只需要一般文書電腦跑 `chrome-devtools-mcp` 與純 CPU 的 `ffmpeg` 剪接。

> **教師必讀**：一般教學電腦**免裝 PyTorch、免下載 3 GB 模型權重、免開 ComfyUI**，預設直接走 **Google Flow `Omni 1.2 Flash` 素材模式＋`@語音`** 即可完成固定配音；下方 `hardware_check.py` 與 `ming_tts_cli.py` 為**選配（選做）**工具，僅供具備 NVIDIA 獨立顯示卡且想在本機離線微調語音的使用者評估使用。

## 1. 雲端與本機分工

| 元件 | 執行位置 | 硬體／帳號需求 | 說明與注意事項 |
|---|---|---|---|
| 圖片生成（角色定妝／首尾幀／封面） | 雲端 **Google Flow**（`角色`／`圖片` 模式） | Google AI Pro / Ultra | **目前不耗用 Flow 點數（0 點）**；`Nano Banana Pro`（Pro 方案 100 次/日）或 `2.1 + 2 Lite`（1,000 張/日）；務必鎖定 **`x 1`**；若開「生成前需確認＝一律」，送件時仍須按單次核准 |
| 影片與固定聲音（對白／旁白／音效） | 雲端 **Google Flow**（`Omni 1.2 Flash` / `Veo 3.1 - Lite`） | Google AI Pro（每月 1,000+ 點）或 Ultra | 強制鎖定 **`x 1`**；**開口講話／固定旁白走 `Omni 1.2 Flash`「素材」模式**掛 `@角色`／場景＋`@Voice`；**精準控畫面／首尾轉場走「影格」模式**；4 秒短鏡建議手動設為 4 秒、台詞建議 **≤ 12 字**；下載：`Omni` 升 `1080p` 限 Plus／Pro／Ultra（免費最高 720p），`Veo 3.1 - Lite` 下載原生 `720p` |
| 剪接、字幕與響度正規化 | 本機 **`ffmpeg`**（`assemble_flow.py`） | 一般 CPU（免 GPU／免顯卡） | 目前腳本固定輸出橫式 `1920x1080 @ 24fps`、−16 LUFS、燒錄字幕、手機版 `720p` 與 `review_1fps.jpg`（`9:16` 直式僅適用 Flow 生成階段）；已避開 Windows `drawtext` 中文路徑崩潰問題 |
| 本機 ComfyUI | **全面暫停／不需要** | 不需要（顧及一般教師無 3D 顯卡或電腦較舊） | 本純雲端版完全不啟動 ComfyUI |
| 選配免 ComfyUI `Ming-3.0-TTS-0.5b`（`tools/ming_tts_cli.py`） | **預設不使用；可依硬體選配** | 建議 **NVIDIA CUDA GPU ≥ 4 GB VRAM（舒適 ≥ 6 GB）＋ ≥ 8 GB RAM**（模型 `BF16` 權重約 2.96 GB） | 可先跑 `python tools/hardware_check.py` 自動偵測硬體與套件：無顯卡或 `< 4 GB` 會直接建議維持純雲端 Flow（`@Voice`）；達標電腦則可由使用者決定是否啟用純 PyTorch 獨立配音，不需 ComfyUI |

## 2. 硬體自動偵測與路線選擇（選做）

想確認目前電腦是否跑得動選配的免 ComfyUI 獨立配音，可先執行硬體偵測（不載入模型、不下載任何檔案）：

```powershell
# 1. 自動偵測 CPU/RAM/GPU/顯存與缺少套件（一般教師僅參考，不需安裝任何 GPU 套件）
python tools/hardware_check.py

# 2. 若顯卡符合門檻（≥ 4–6 GB NVIDIA VRAM）且決定啟用本機獨立 Ming-3.0-TTS：
#    (a) 安裝 CUDA 版 PyTorch 與推論套件（依本機 CUDA 驅動選用對應 whl，以下為 cu128 範例）
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
pip install transformers tokenizers safetensors onnxruntime soundfile opencc huggingface_hub

#    (b) 預覽下載清單（從固定版本 inclusionAI/Ming-3.0-tts-0.5b 取得約 2.96 GB 權重與 campplus.onnx）
python tools/ming_tts_cli.py --download --dry-run

#    (c) 實際下載並以 voice_design 模式試唸一句（或略過 --download 直接以 --model-dir 指到本機權重）
python tools/ming_tts_cli.py --download --task voice_design --style "溫暖沈穩的男聲說書人，吐字清晰" --text "今天我們來看一個有趣的小故事。" --out test_ming.wav
```

- **為什麼預設仍然用純雲端 Flow？** 多數教師與一般筆電沒有 NVIDIA 獨立顯卡，純 CPU 跑 `Ming-3.0-TTS` 生成速度極慢且需額外安裝 PyTorch 與下載約 3 GB 模型。未達門檻時 `ming_tts_cli.py` 會預設安全攔截（絕不靜默退回 CPU）；唯使用者明確成對傳入 `--allow-cpu --device cpu` 才允許 CPU 慢速試跑。

## 3. 點數防呆原則

- **生成前確認＝一律**：保留 Flow「生成前需確認」設定，由使用者授權後才點擊單次「核准」。
- **循序單鏡送件**：一次送 1 張圖或 1 鏡影片，等結果完成並檢查後再送下一項，避免並發觸發風控驗證（reCAPTCHA）。
- **遇驗證碼交給人**：如頁面跳出 reCAPTCHA 或登入驗證，立即停手請使用者親自完成，嚴禁自動嘗試繞過。
