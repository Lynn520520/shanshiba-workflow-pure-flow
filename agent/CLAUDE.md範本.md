# 專案規則範本（純雲端 Google Flow 版）

> 把這份存成你新短片專案根目錄的 `CLAUDE.md`（或交給 Antigravity / Codex 讀取）。

## 專案工作流（100% Google Flow：圖片・影片・聲音全雲端生成）

1. **所有回應與產出文件使用繁體中文（台灣）**。
2. **預設不使用本機 ComfyUI、Ming-3.0-TTS 與 cosy_vc 換聲**：顧及多數教師電腦無獨立 3D 顯卡或規格較舊，本工作流**全面暫停**所有本機 GPU 模型生成，改以 Google Flow 內建角色語音固定聲音。
3. **角色定妝與首尾幀生成（0 點數、暖色大光圈電影預設）**：
   - 先於 `https://flow.google.com/` 的 **`角色`** 頁建立角色（推薦 **`Nano Banana Pro`**，採 `85mm f/1.2` 大光圈特寫＋黃金時刻暖琥珀底片色調，避免冷灰棚拍）並以 **`選取語音`** 綁定固定音色。
   - 再切至 **`圖片`** 模式（鎖 **`x 1`**、0 點）引用該角色生成各鏡 **首幀／尾幀**，先人工審圖過關再進影片模式（若設定確認＝一律則依提示按單次核准）。
   - 上傳本地參考圖前先執行 `python flow/flow_stage.py stage <圖片>` 中轉至系統暫存目錄。
4. **影片與固定聲音雙策略（依分鏡情境選擇，強制鎖 `x 1`）**：
   - 使用官方 `chrome-devtools` MCP 驅動 `https://flow.google.com/`（先讀 `agent/skills/flow-video/SKILL.md`）。
   - **人物開口講話或固定畫外旁白 → 預設用 `Omni 1.2 Flash`「影片 → 素材」模式**：同時掛載 **`@角色`**（或場景參考圖）＋ **`@語音`**（官方僅列 `Omni 1.2 Flash` 素材模式支援 `@Voice`；`Veo 3.1 - Lite` 素材模式僅 8 秒且未列 `@Voice`）。
   - **精準控制畫面構圖／首尾幀轉場 → 預設用「影片 → 影格」模式**：於 **`開始`**（或 `開始`＋`結束` 雙幀）放入已驗收的圖檔，提示詞寫明環境音與 `nobody speaks, no spoken dialogue`。若同一場既要鎖死首尾畫面又要講話固定音色，拆成兩鏡。
   - 送件扣點前須取得使用者明確授權；遇驗證碼由使用者親自處理。
   - 建議於滑桿手動設為 **4 秒**、單鏡台詞建議 **≤ 12 字**，開拍前跑 `python flow/flow_stage.py check-lines <shots.json>`（只檢字數）；`collect` 後仍須人工聽審音訊。
5. **後製與自審**：
   - 使用 `python pipeline/template_flow/assemble_flow.py` 以純 `ffmpeg` 剪接（目前固定輸出橫式 `1920×1080 @ 24fps`、−16 LUFS、字幕使用源石黑體粗體；`9:16` 僅適用生成階段）。
   - 交片前執行 `tools\preflight.cmd check` 與逐格檢視 `review_1fps.jpg`（檢查畫面連戲、冒人、手部變形、聲音清晰度與字幕）。
   - 上架資料依 `agent/skills/upload-pack/SKILL.md` 產出並跑 `check_pack.py`。
