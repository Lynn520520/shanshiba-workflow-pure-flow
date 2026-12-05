# 專案規則範本（純雲端 Google Flow 版）

> 把這份存成你新短片專案根目錄的 `CLAUDE.md`（或交給 Antigravity / Codex 讀取）。

## 專案工作流（100% Google Flow：圖片・影片・聲音全雲端生成）

1. **所有回應與產出文件使用繁體中文（台灣）**。
2. **暫停本機 ComfyUI 與本機配音**：本工作流**全面暫停**任何本機 ComfyUI、Ming-3.0-TTS、cosy_vc / BreezyVoice、Qwen-Image、MiniMax H3 生成，不需本機 GPU 算圖。
3. **圖片生成（定妝／場景母版／首幀／封面）**：
   - 一律於 `https://flow.google.com/` 切換圖像模式生成，鎖定數量 **`x 1`**。
   - 上傳本地參考圖前先執行 `python flow/flow_stage.py stage <圖片>` 中轉至系統暫存目錄。
4. **影片與聲音生成（對白／旁白／音效）**：
   - 使用官方 `chrome-devtools` MCP 驅動 `https://flow.google.com/`（先讀 `agent/skills/flow-video/SKILL.md`）。
   - 模型：`Omni 1.2 Flash`（預設）或 `Veo 3.1 - Lite`，數量強制鎖定 **`x 1`**。
   - 送件扣點前須先取得使用者明確授權；遇驗證碼或帳號檢查由使用者親自處理。
   - 4 秒預設鏡台詞控制在 **10–12 字內**，開拍前跑 `python flow/flow_stage.py check-lines <shots.json>`。
   - 露嘴對白、鏡頭外旁白與環境音效皆寫入 Flow 提示詞，由 Google Flow 原生生成聲音。
5. **後製與自審**：
   - 使用 `python pipeline/template_flow/assemble_flow.py` 以純 `ffmpeg` 剪接（1920×1080 @ 24fps、−16 LUFS、字幕使用源石黑體粗體）。
   - 交片前執行 `tools\preflight.cmd check` 與逐格檢視 `review_1fps.jpg`（檢查畫面連戲、冒人、手部變形、聲音清晰度與字幕）。
   - 上架資料依 `agent/skills/upload-pack/SKILL.md` 產出並跑 `check_pack.py`。
