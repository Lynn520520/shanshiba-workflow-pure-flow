# 硬體與雲端規格說明：純雲端 Google Flow 版

本版本把所有 **圖片（定妝／首幀／封面）、影片與聲音（對白／旁白／音效）** 全部交給雲端 **Google Flow**（`https://flow.google.com/`），**已全面暫停本機 ComfyUI 與本機 AI 配音／換聲工具**。本機只需要一般文書電腦跑 `chrome-devtools-mcp` 與純 CPU 的 `ffmpeg` 剪接。

> **教師必讀**：一般教學電腦**免裝 PyTorch、免下載 3 GB 模型權重、免開 ComfyUI**，預設直接走 **Google Flow `Omni 1.2 Flash` 素材模式＋`@語音`** 即可完成固定配音；下方 `hardware_check.py`（Windows 可直接雙擊 `tools/check_hardware.cmd`）與 `ming_tts_cli.py`／`cosy_vc_cli.py` 均為**選配（選做）**工具，僅供具備 NVIDIA 獨立顯示卡且想在本機離線配音或換聲的使用者評估使用。

## 1. 雲端與本機分工

| 元件 | 執行位置 | 硬體／帳號需求 | 說明與注意事項 |
|---|---|---|---|
| 圖片生成（角色定妝／首尾幀／封面） | 雲端 **Google Flow**（`角色`／`圖片` 模式） | Google AI Pro / Ultra | **目前不耗用 Flow 點數（0 點）**；`Nano Banana Pro`（Pro 方案 100 次/日）或 `2.1 + 2 Lite`（1,000 張/日）；務必鎖定 **`x 1`**；若開「生成前需確認＝一律」，送件時仍須按單次核准 |
| 影片與固定聲音（對白／旁白／音效） | 雲端 **Google Flow**（`Omni 1.2 Flash` / `Veo 3.1 - Lite`） | Google AI Pro（每月 1,000+ 點）或 Ultra | 強制鎖定 **`x 1`**；**開口講話／固定旁白走 `Omni 1.2 Flash`「素材」模式**掛 `@角色`／場景＋`@Voice`；**精準控畫面／首尾轉場走「影格」模式**；4 秒短鏡建議手動設為 4 秒、台詞建議 **≤ 12 字**；下載：`Omni` 升 `1080p` 限 Plus／Pro／Ultra（免費最高 720p），`Veo 3.1 - Lite` 下載原生 `720p` |
| 剪接、字幕與響度正規化 | 本機 **`ffmpeg`**（`assemble_flow.py`） | 一般 CPU（免 GPU／免顯卡） | 目前腳本固定輸出橫式 `1920x1080 @ 24fps`、−16 LUFS、燒錄字幕、手機版 `720p` 與 `review_1fps.jpg`（`9:16` 直式僅適用 Flow 生成階段）；已避開 Windows `drawtext` 中文路徑崩潰問題 |
| 本機 ComfyUI | **全面暫停／不需要** | 不需要（顧及一般教師無 3D 顯卡或電腦較舊） | 本純雲端版完全不啟動 ComfyUI |
| 選配免 ComfyUI `Ming-3.0-TTS-0.5b`（`tools/ming_tts_cli.py`） | **預設不使用；可依硬體選配** | 建議 **NVIDIA CUDA GPU ≥ 4 GB VRAM（舒適 ≥ 6 GB）＋ ≥ 8 GB RAM**（模型 `BF16` 權重約 2.96 GB） | 可先雙擊 `tools/check_hardware.cmd` 或跑 `python tools/hardware_check.py` 自動偵測：無顯卡或 `< 4 GiB` 直接建議維持純雲端 Flow（`@Voice`）；達標電腦則可自行決定是否從文字直接生成／克隆對白，不需 ComfyUI |
| 選配免 ComfyUI `cosy_vc`（`tools/cosy_vc_cli.py`） | **預設不使用；可依硬體選配** | 建議 **NVIDIA CUDA GPU ≥ 2 GiB VRAM（舒適 ≥ 4 GiB）＋ 獨立 Python 3.10 BreezyVoice 環境** | 保留 Flow 原片講話的時間軸與語調，僅將音色替換為指定參考音色（輸出 22050 Hz 單聲道 WAV）；需另 clone `mtkresearch/BreezyVoice` 並下載 `MediaTek-Research/BreezyVoice` 模型 |

## 2. 硬體自動偵測與路線選擇（選做）

想確認目前電腦是否跑得動選配的免 ComfyUI 獨立語音工具，可直接雙擊 **`tools\check_hardware.cmd`** 或執行指令（不載入模型、不下載任何檔案）：

```powershell
# 1. 自動偵測 CPU/RAM/GPU/顯存與缺少套件（一般教師僅參考，不需安裝任何 GPU 套件）
python tools/hardware_check.py

# 2A. 選配路線 A（文字直接生成／克隆固定聲線：Ming-3.0-TTS-0.5b）
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
pip install transformers tokenizers safetensors onnxruntime soundfile opencc huggingface_hub
python tools/ming_tts_cli.py --download --dry-run
python tools/ming_tts_cli.py --download --task voice_design --style "溫暖沈穩的男聲說書人，吐字清晰" --text "今天我們來看一個有趣的小故事。" --out test_ming.wav

# 2B. 選配路線 B（保留原片嘴型與語調、只換音色：cosy_vc / BreezyVoice）
#     上游 requirements.txt 含 Linux 專用套件（如 deepspeed / tensorrt / WeTextProcessing）；
#     Windows 請另建 Python 3.10 虛擬環境，依實測相容版本安裝：
#       pip install torch==2.7.1 torchaudio --index-url https://download.pytorch.org/whl/cu128
#       pip install conformer==0.3.2 diffusers==0.32.0 HyperPyYAML==1.2.2 omegaconf==2.3.0 hydra-core==1.3.2 lightning==2.2.4 librosa==0.10.2 soundfile==0.12.1 pyarrow inflect openai-whisper onnxruntime-gpu==1.23.2
#     並 clone https://github.com/mtkresearch/BreezyVoice （含 third_party/Matcha-TTS）及下載 MediaTek-Research/BreezyVoice 模型後執行：
python tools/cosy_vc_cli.py --breezy-dir path\to\BreezyVoice\code --vc-model-dir path\to\BreezyVoice\model --src 原片人聲.wav --ref 目標角色音.wav --out 換聲後.wav
```

- **為什麼預設仍然用純雲端 Flow？** 多數教師與一般筆電沒有 NVIDIA 獨立顯卡，純 CPU 跑 `Ming-3.0-TTS` 或 `cosy_vc` 生成速度極慢且需額外安裝 PyTorch 與數 GB 模型。未達門檻時兩支選配 CLI 都會預設安全攔截（絕不靜默退回 CPU）；唯使用者明確成對傳入 `--allow-cpu --device cpu` 才允許 CPU 慢速試跑。
- **各項選配門檻與功能邊界**：
  - `Ming-3.0-TTS-0.5b`：建議 `≥ 4 GiB`（舒適 `≥ 6 GiB`）供 BF16；若 GPU 不支援 BF16 或指定 `--precision fp32` 則改採 `≥ 6 GiB`（舒適 `≥ 8 GiB`），且 CPU 模式禁止使用 `bf16`。
  - `cosy_vc`（BreezyVoice 換聲）：建議 `≥ 2 GiB`（舒適 `≥ 4 GiB`）且須啟用 `onnxruntime-gpu` 的 `CUDAExecutionProvider`（`hardware_check.py` 會以最小 ONNX 探針確認 CUDA EP 實際載入，而 `speech_tokenizer_v1.onnx` 本身少量形狀算子依上游圖結構保留於 CPU EP）；單句預設截斷上限 `30 秒`（參考音 `12 秒`），**保留原片講話節奏與發音，只替換音色（近似對嘴）**，若原片唸錯字仍應重抽或改以 TTS 重配。

## 3. 點數防呆原則

- **生成前確認＝一律**：保留 Flow「生成前需確認」設定，由使用者授權後才點擊單次「核准」。
- **循序單鏡送件**：一次送 1 張圖或 1 鏡影片，等結果完成並檢查後再送下一項，避免並發觸發風控驗證（reCAPTCHA）。
- **遇驗證碼交給人**：如頁面跳出 reCAPTCHA 或登入驗證，立即停手請使用者親自完成，嚴禁自動嘗試繞過。
