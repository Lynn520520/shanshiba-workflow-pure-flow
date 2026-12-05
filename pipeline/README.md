# pipeline：每支片的製作腳本（純雲端 Google Flow 版）

> **做新片請用 [`template_flow/`](template_flow/README.md)**：圖片（角色定妝／首幀）、影片與原生聲音全部由 Google Flow 生成，再用純 `ffmpeg` 的 `assemble_flow.py` 組裝成 1080p 成片＋手機版＋1fps 審查總表。

## 執行順序

1. 用 `agent/skills/shanshiba-drama` 寫劇本與分鏡表，輸出 `shots.json`（每鏡台詞建議 ≤ 12 字），並跑 `python flow/flow_stage.py check-lines shots.json`。
2. 透過 `chrome-devtools` MCP 操作 `https://flow.google.com/`：
   - **圖像模式（鎖定 `x 1`）**：生成角色定妝與各鏡首幀圖（可直接在 Flow 媒體庫沿用）。
   - **影片模式（`Omni 1.2 Flash` 或 `Veo 3.1 - Lite`，鎖定 `x 1`）**：掛載首幀＋寫入含對白／旁白／音效的提示詞，逐鏡生成並下載 `1080p 已提升畫質`。
3. 用 `python flow/flow_stage.py collect --file ... --out work/<shot_id>/flow_raw.mp4` 驗證歸檔。
4. 用 `python pipeline/template_flow/assemble_flow.py shots.json --work-dir work --out-dir cut` 產出 1080p 成片、720p 手機版與 `review_1fps.jpg`。
5. 跑 `tools\preflight.cmd check cut\<片名>_1080p.mp4` 並人工逐鏡檢視審查圖後交付。
