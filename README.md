# 山獅霸的多重宇宙：純雲端 Google Flow 製片工作流（圖片・影片・聲音全由 Flow 生成）

YouTube 頻道「山獅霸的多重宇宙」的**純雲端 Google Flow** 製片方案：每支片 1–3 分鐘、16:9 或 9:16、24fps。劇本由 AI agent（Antigravity / Claude Code / Codex）協作，**預設所有圖片（角色定妝、首幀、封面）、影片與聲音（開口講話請預設走 `Omni 1.2 Flash` 素材模式＋`@語音`）全部由 Google Flow（`flow.google.com`）透過官方 `chrome-devtools` MCP 雲端生成**；一般教師電腦**免裝 PyTorch、免下載 3 GB 權重、免開 ComfyUI**（另附選做的 `tools/hardware_check.py` 供具獨顯使用者評估是否啟用選配的免 ComfyUI `Ming-3.0-TTS`）。

> 原專案的本人照片、本人克隆聲音、API 金鑰、第三方素材、角色定妝照都沒有放進來。

## 1. 這份是給誰的

| 項目 | 內容 |
|---|---|
| 帳號需求 | 已訂閱 **Google AI Pro**（每月 1,000+ Flow 點數）或 **Google AI Ultra** 的 Google 帳號 |
| 本機硬體 | **一般文書筆電即可**（Windows / macOS / Linux；不需獨立 3D 顯卡、不裝 ComfyUI、預設不用本機 `Ming-3.0-TTS` 或 `cosy_vc`） |
| 瀏覽器控制 | 官方 **Chrome DevTools MCP**（`chrome-devtools-mcp --autoConnect`），直接沿用專用 Chrome 設定檔的已登入狀態，不需安裝非官方擴充套件 |
| 圖片與風格建議 | Flow **`角色`** ＋ **`圖片`** 模式（**0 點**；推薦 `Nano Banana Pro` 暖色大光圈電影感 `85mm f/1.2`，數量鎖定 **`x 1`**） |
| 影片與固定聲音策略 | **`Omni 1.2 Flash`** / **`Veo 3.1 - Lite`**（鎖 **`x 1`**）：**開口講話／固定旁白用 `Omni 1.2 Flash`「素材」模式**（`@角色`＋`@語音` 固定聲音）；**精準控畫面／首尾轉場用「影格」模式** |

詳細操作：[flow/README.md](flow/README.md)、[docs/hardware.md](docs/hardware.md)、[AGENT_SETUP.md](AGENT_SETUP.md)

### 三分鐘上手（純 Google Flow 版，PowerShell）

```powershell
# 1. 安裝官方 Chrome DevTools MCP 設定（固定版本 1.15.0，預設不建 .bak 備份；--dry-run 只顯示新增條目）
python setup/install_chrome_devtools_mcp.py

# 2. 在你的 AI 用戶端刷新 MCP 伺服器，並在專用 Chrome 設定檔開啟：
#    chrome://inspect/#remote-debugging  → 勾選 Allow remote debugging for this browser instance
#    並登入 https://flow.google.com/

# 3. 設定環境變數（cmd.exe 可直接執行 configs\profile.cmd）、檢查分鏡台詞字數（4 秒短鏡建議 ≤ 12 字/鏡）
$env:VIDEO_BACKEND = "flow"; $env:IMAGE_BACKEND = "flow"; $env:AUDIO_BACKEND = "flow"; $env:LOCAL_COMFYUI = "paused"
python flow/flow_stage.py check-lines pipeline/template_flow/shots_example.json
```

> ⚠️ **授權與條款提醒**：本 repo 程式碼為 **MIT**、文件為 **CC BY-NC 4.0**。使用 **Google Flow** 須遵守 Google 服務條款，遇 reCAPTCHA 或登入驗證須由使用者親自操作，不得繞過。公開發布 AI 生成影片與圖像時，請依平台規範標示為 AI 生成內容。

## 2. 流程一覽

```
選題 → 劇本 ─✅─→ Flow 生圖（角色定妝／首尾幀，0 點鎖定 x 1）─✅─→ Flow 生片（講話走素材+@語音 / 控畫面走影格，鎖定 x 1）
     → 下載（Omni Plus/Pro/Ultra 升 1080p、免費最高 720p；Veo Lite 原生 720p）→ flow_stage.py collect 驗視訊與音軌數＋人工聽審
     → ffmpeg 純剪接組裝（橫式 1080p / 手機版 / -16 LUFS / 字幕）→ 審查與片尾 ─✅─→ Flow 封面＋YouTube 上架包
                                                                       ✅ = 人工驗收關卡
```

## 3. 目錄

```
README.md
AGENT_SETUP.md              ⭐ 給 AI agent 與使用者的極簡安裝手冊（僅 Chrome DevTools MCP + ffmpeg）
flow/
  README.md                 ⭐ Google Flow 純雲端規格、點數防呆與四大避坑指南
  flow_stage.py             ⭐ 首幀暫存（TEMP 限制繞開）、Downloads 歸檔驗證、4 秒台詞字數檢查
setup/
  install_chrome_devtools_mcp.py  一鍵註冊官方 chrome-devtools-mcp（自動 --autoConnect）
agent/
  CLAUDE.md範本.md          純 Google Flow 版專案規則範本
  skills/flow-video/        ⭐ Google Flow 純雲端拍片技能（圖片＋影片＋聲音全由 Flow 生成）
  skills/shanshiba-drama/   短劇編劇與分鏡檢查技能（已對齊 Flow 4 秒鏡規則）
  skills/upload-pack/       封面與 YouTube 上架包技能（封面改用 Flow 生圖）
  skills/codex-review/      外部審核副手技能
pipeline/
  template_flow/            ⭐ Flow 版 4 鏡範例分鏡（shots_example.json）與純 ffmpeg 組裝腳本（assemble_flow.py）
tools/
  check_hardware.cmd        ⭐ Windows 雙擊一鍵啟動硬體與路線檢查
  hardware_check.py         ⭐ 偵測 GPU/VRAM/環境，給出「純雲端 Flow vs 選配 Ming-3.0-TTS / cosy_vc」建議
  ming_tts_cli.py           ⭐ 免 ComfyUI 獨立版 Ming-3.0-TTS-0.5b CLI（選配；預設不啟用）
  ming_standalone/          免 ComfyUI 純 PyTorch Ming-3.0-TTS 推論套件
  cosy_vc_cli.py            ⭐ 免 ComfyUI 獨立版 BreezyVoice / cosy_vc 換聲 CLI（選配；預設不啟用）
  （另有 preflight、framecheck、stutter、blurcheck 等純 CPU / ffmpeg 審查工具）
sfx/                        58 個 Freesound CC0 音效
templates/                  片尾範本與素材
configs/profile.cmd         純 Google Flow 版環境變數（LOCAL_COMFYUI=paused）
```

## 4. 四個實測經驗（動工前必讀）

1. **只用官方 `chrome-devtools-mcp --autoConnect`**：實測第三方 `google-flow-mcp`（v0.2.3）寫死舊網域與英文 UI 標籤，在繁體中文 `flow.google.com` 會卡死逾時；官方 `chrome-devtools` 數秒即可繼承專用 Chrome 登入態。
2. **上傳檔案一定要先中轉系統暫存目錄**：`chrome-devtools-mcp` 預設僅允許上傳 `os.tmpdir()`（`$env:TEMP`）或已設定 workspace roots 內的檔案，直接傳專案路徑會被擋 `Access denied`；一律先跑 `python flow/flow_stage.py stage <圖片>`（若首幀剛在同一個 Flow 專案生成，直接從媒體庫點選即可）。
3. **4 秒鏡台詞建議 ≤ 12 字＋雙分鏡策略**：建議手動將 `Omni 1.2 Flash` 片長設為 **4 秒**，單鏡台詞建議 **≤ 12 字**（送件前跑 `flow_stage.py check-lines` 檢查字數）。**人物要開口講話或固定畫外旁白，請預設使用 `Omni 1.2 Flash`「影片 → 素材」模式**（才能同時掛 `@角色`／背景＋`@語音` 固定聲音）；**要精準控制首尾構圖或轉場請用「影片 → 影格」模式**；兩者兼具則拆鏡拍攝。
4. **預設免 3D 顯卡；另附硬體偵測＋選配免 ComfyUI `Ming-3.0-TTS`**：角色定妝與首尾幀在 Flow 用 `Nano Banana Pro`（0 點、鎖 `x 1`）採暖色大光圈電影預設免費先審後拍；聲音預設交由 Flow 角色語音於 `Omni 1.2 Flash` 素材模式固定輸出（不啟動 ComfyUI）。若你的電腦有獨立 NVIDIA GPU，可先執行 `python tools/hardware_check.py` 自動偵測硬體與顯存，自行決定是否啟用純 PyTorch 免 ComfyUI 的 `tools/ming_tts_cli.py`。最後由 `assemble_flow.py` 以純 `ffmpeg` 統一橫式 `1080p`、字幕與 −16 LUFS 響度。

## 5. 授權

| 內容 | 授權 | 檔案 |
|---|---|---|
| 本 repo 程式碼（`*.py`、`*.cmd`、設定檔） | **MIT** | [LICENSE](LICENSE) |
| 本 repo 文件與素材（`*.md`、技能文字、範例圖） | **CC BY-NC 4.0** | [LICENSE-docs.md](LICENSE-docs.md) |
| 第三方工具與 CC0 音效 | 各自授權 | [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |
