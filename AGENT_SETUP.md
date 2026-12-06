# AGENT_SETUP：給 AI agent 與使用者的安裝手冊（純 Google Flow 版）

> 本版本預設為 **100% 雲端 Google Flow 版**：所有圖片（定妝／首幀／封面）、影片與聲音（開口對白與旁白預設走 `Omni 1.2 Flash`「素材」模式＋`@語音`）皆由雲端 `https://flow.google.com/` 透過官方 `chrome-devtools-mcp@1.15.0` 生成。
> **一般教師免裝 PyTorch、免下載 3 GB 模型權重、亦不啟動 ComfyUI**；下方僅另附選做的 `tools/hardware_check.py` 硬體檢查，供想評估是否啟用選配免 ComfyUI `Ming-3.0-TTS` 的使用者參考。

---

## 0. 前置軟體檢查（免 GPU）

| 項目 | 需求 | 怎麼確認 |
|---|---|---|
| 作業系統 | Windows 10/11（亦支援 macOS / Linux） | `winver` |
| Chrome | Google Chrome ≥ 144（建議建立**專用 Chrome 設定檔**僅登入製片帳號） | Chrome 右上角「說明 → 關於 Google Chrome」 |
| Node.js | ≥ 20（附 `npx`） | `node -v` |
| Python | 3.10–3.12（執行本機輔助腳本與 `ffmpeg` 串接） | `python --version` |
| Git & ffmpeg | 已在 PATH（含 `ffprobe`） | `git --version`；`ffmpeg -version` |

> 若需要執行 `tools/preflight.py`、`tools/stutter.py`、`tools/blurcheck.py` 等選用畫質檢查工具，僅需加裝純 CPU 套件：`pip install numpy opencv-python pillow`。

---

## 1. 設定官方 Chrome DevTools MCP（驅動 Google Flow）

> 下方指令預設於 **Windows PowerShell 5.1** 執行（不使用 `&&`）。先把 `<REPO>` 換成你 clone 本 repo 的實際路徑。

1. **Antigravity / Claude Code**：執行安裝腳本（寫入 `chrome-devtools-mcp@1.15.0`，保留既有設定；預設**不建立 `.bak` 複本**，加 `--dry-run` 只會印出 `chrome-devtools` 條目本身）：
   ```powershell
   python setup/install_chrome_devtools_mcp.py --dry-run
   python setup/install_chrome_devtools_mcp.py
   ```
   （Claude Code 請加 `--client claude`。）
2. **Codex CLI 註冊（`~/.codex/config.toml`）**：
   ```powershell
   codex mcp add chrome-devtools -- npx -y chrome-devtools-mcp@1.15.0 --autoConnect
   codex mcp list
   ```
3. **刷新你的 AI 用戶端 MCP**：
   - Antigravity：**Settings → Customizations → Installed MCP Servers → Refresh**，確認 `chrome-devtools` 已啟用。
   - Claude Code／Codex：重新啟動或重載 MCP 設定。
4. **安裝技能至全域或專案目錄**：
   - Antigravity 全域技能目錄：將 `agent/skills/*` 複製到 `%USERPROFILE%\.gemini\config\skills\`。
   - Claude Code：將 `agent/skills/*` 複製到專案 `.claude/skills/` 或 `%USERPROFILE%\.claude\skills\`。
5. **開啟專用 Chrome 設定檔並啟用遠端偵錯一次**：
   - 基於資安隔離，建議建立獨立的 Chrome Profile（只登入要跑 Flow 的 Google 帳號，不共用日常網銀／密碼工作檔）。
   - 開啟分頁前往 `chrome://inspect/#remote-debugging`，勾選 **`Allow remote debugging for this browser instance`**。
   - 開啟分頁前往 `https://flow.google.com/` 並登入您的 **Google AI Pro / Ultra** 帳號。

---

## 2. 安裝驗收

1. **檢查分鏡台詞字數檢查與組裝工具**：
   ```powershell
   python flow/flow_stage.py check-lines pipeline/template_flow/shots_example.json
   python pipeline/template_flow/assemble_flow.py --help
   ```
2. **檢查 Chrome DevTools MCP 連線**：
   - 請 Agent 呼叫 `chrome-devtools` 的 `list_pages`（及 `new_page` 開啟 `https://flow.google.com/`）。
   - 第一次連入時 Chrome 上方可能會跳出允許提示，請使用者點「允許」，之後即可繼承登入態進入 Flow 工作區（**未獲明確授權前絕不點擊核准扣點**）。
3. **確認硬體路線建議與本機 ComfyUI 暫停狀態**：
   - 雙擊 `tools/check_hardware.cmd` 或執行 `python tools/hardware_check.py` 查看本機硬體建議（無 NVIDIA GPU 或顯存 `< 4 GB` 會建議維持純雲端 Google Flow；若具備獨立顯卡且想使用本機離線配音／換聲，報告會列出選配 `tools/ming_tts_cli.py` 與 `tools/cosy_vc_cli.py` 的說明）。
   - 執行 `python flow/flow_stage.py dub` 應回傳 `[paused]` 提示，確保預設流程不會誤觸任何本機 ComfyUI 服務。
