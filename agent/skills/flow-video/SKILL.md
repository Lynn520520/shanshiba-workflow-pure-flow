---
name: flow-video
description: 使用官方 chrome-devtools MCP 操作 Google Flow（flow.google.com）生成短片所需的所有圖片（定妝、首幀、封面）、影片與原生聲音（對白、旁白、音效），並以 ffmpeg 剪接成片。本版已全面暫停本機 ComfyUI 與本機配音／換聲工具。
---

# flow-video：純雲端 Google Flow 拍片技能（圖片・影片・聲音全由 Flow 生成）

> **模式鎖定**：本技能全面使用 **Google Flow（`https://flow.google.com/`）** 生成**圖片（首幀／定妝／封面）、影片與原生聲音（對白／旁白／音效）**。
> **已暫停所有本機 ComfyUI、Ming-3.0-TTS、cosy_vc / BreezyVoice、Qwen-Image、MiniMax H3 等本機生成工具**，切勿在本流程中啟動或呼叫 ComfyUI。

---

## 0. 安全與點數紅線（必守）

1. **未獲得使用者明確授權扣點前，絕不點擊「核准」或「一律核准」**；送件前依 Flow 介面即時顯示預估點數並回報使用者。
2. **遇 reCAPTCHA／帳號驗證／風控提示（`unusual activity`）立刻停手**：請使用者在專用 Chrome 視窗親自完成，嚴禁嘗試任何繞過動作。
3. **循序低併發送件**：一次送 1 張圖或 1 鏡影片，等生成完並確認／下載後，再送下一項；嚴禁多執行緒併發。
4. **圖片與影片皆鎖定 `x 1`**：Flow 圖像模式預設可能是 `x 2`（甚至 `x 4`），每次切換圖像或影片模式時都務必確認「生成結果數量」鎖定為 **`x 1`**，避免多扣點數。

---

## 1. 連線與工作區確認

1. 呼叫 `chrome-devtools` `list_pages` 確認是否連上 Chrome。
   - 若找不到 `DevToolsActivePort` 或逾時：請使用者開啟專用 Chrome 設定檔，前往 `chrome://inspect/#remote-debugging` 勾選 **`Allow remote debugging for this browser instance`**，並在出現提示時點擊「允許」。
2. 找到或開啟 `https://flow.google.com/`（或既有的 `/project/<uuid>` 分頁），用 `take_snapshot` 確認已登入且進入 Flow 工作區。
3. 展開垂直選單（Angular CDK Overlay）後若擋住其他按鈕，按 `Escape`（`press_key`）或點面板關閉鈕收起再操作。

---

## 2. 第一階段：使用 Google Flow 建立角色（綁語音）與生成暖色電影首尾幀（0 點）

1. **建立角色與固定語音（免顯卡／免本機 TTS）**：
   - 切至 Flow 左側 **`角色` → `新角色`**，推薦選用 **`Nano Banana Pro`**（Google AI Pro 每日 100 次、0 點；亦可用 `Nano Banana 2.1` 每日 1,000 張共用上限）。
   - 採**暖色大光圈電影感**預設：避免冷灰棚拍與冷藍服裝，用 **`85mm f/1.2` 胸上特寫＋奶油淺景深＋黃金時刻窗光／夕陽逆光＋35mm 底片暖琥珀色調**建立主角定妝照。
   - 在角色頁點擊 **`選取語音`**，挑選基礎音色、設定 **`自訂風格`**（語氣／腔調）並以 **`對話範例`** 試聽後點 **`新增至角色`**，作為全片統一音色。
2. **用圖像模式先生成各鏡首幀／尾幀（鎖 `x 1`、0 點）**：
   - 在 Flow 提示詞面板切換至 **`圖片`** 模式，比例選 `16:9`（或 `9:16`，注意目前後製 `assemble_flow.py` 固定輸出橫式 `1920×1080`）、數量強制鎖定 **`x 1`**（預設常為 `x 2`）、模型選 **`Nano Banana Pro`**（或 `2.1`）。
   - 點「`+` 新增素材」選取建好的 **`角色`**（及場景母版），依序生成各鏡 **首幀**（要做雙幀轉場可一併生成 **尾幀**）；動作鏡首幀只畫「動作開始前」的單一姿勢，避免畫面變成上下／左右分割。
   - 若使用本機圖片（例如複雜文字板書或圖表），執行 `python flow/flow_stage.py stage <本地圖片>` 中轉後透過 `upload_file` 上傳。
   - 若設定「生成前需確認＝一律」，點擊生成後請先向使用者確認再按單次「核准」（生圖目前 0 點）。生成完成後逐張審圖確認畫質、手腳、眼鏡、服裝與暖色光影一致（避免亂碼字）；過關才進入影片階段，大幅減少廢片點數損耗。

---

## 3. 第二階段：依分鏡情境二擇一生成影片（素材模式 vs. 影格模式）

> **預設聲音政策**：考量多數教師電腦沒有獨立 3D 顯卡，**預設不使用 `Ming-3.0-TTS` 與 `cosy_vc` 換聲**，全部透過 Google Flow 原生語音／環境音完成。
> **Flow 官方模式限制**：`@語音`（角色綁定音色／語音素材）**官方僅列於 `Omni 1.2 Flash`＋「影片 → 素材」模式支援**（`Veo 3.1 - Lite` 素材模式僅支援 8 秒且未列 `@Voice`）；切換到「影格」模式時無法掛載 `@語音`（硬送會報錯）。

1. **先選擇本鏡的分鏡策略（與拆鏡規則）**：
   - **策略 A — 人物開口講話或固定畫外旁白 → 預設使用 `Omni 1.2 Flash`「影片 → 素材」模式（Ingredients）**：
     1. 點提示詞右側膠囊 → 選 **`影片`** → **`素材`**，鎖定比例、模型 **`Omni 1.2 Flash`**、片長手動設為 **4 秒**（或依句長調整）與數量 **`x 1`**、生成前確認 **`一律`**。
     2. 點左下 **`+ 新增素材`**，同時掛載 **`@角色`**（人物開口鏡）或背景／物件參考圖（固定畫外旁白鏡）＋ **`@語音`**（角色綁定或專案同一支固定音色），必要時可加掛場景或道具圖。
     3. 檢查台詞字數（4 秒短鏡建議 **≤ 12 字**，`check-lines` 僅檢字數）：
        ```powershell
        python flow/flow_stage.py check-lines <shots.json>
        ```
     4. 用 `fill` 填入提示詞（指定人物表情、動作、台灣口音國語台詞、說完微停閉嘴，或畫外旁白與環境音，並加 `no new people appear, no extra text, no cuts`）。
   - **策略 B — 精準控制畫面構圖／首尾轉場鏡頭 → 預設使用「影片 → 影格」模式（Frames）**：
     1. 適用於無開口對白鏡頭（空景、表情特寫反應鏡、動作細節、兩張定稿圖之間的過場）。
     2. 點提示詞右側膠囊 → 選 **`影片`** → **`影格`**，鎖定比例、模型（`Omni 1.2 Flash` 或 `Veo 3.1 - Lite`）、片長、數量 **`x 1`** 與生成前確認 **`一律`**。
     3. 將圖像模式先審過的首／尾幀圖放進 **`開始`**（首幀），或同時放入 **`開始`＋`結束`** 生成平滑轉場（若圖不在同一個專案，一樣用 `flow_stage.py stage` 上傳並在清單顯式點擊新檔名防呆）。
     4. 用 `fill` 描述兩幀之間的運鏡或動作，並明確寫上環境音／動作音與 `nobody speaks, no spoken dialogue`。
   - **拆鏡規則**：若同一場戲既要精準鎖死首尾幀構圖、又要角色開口說話並維持固定音色，**拆成兩鏡**——先用「影格」拍無對話的動作或畫面轉場，再接「素材（`@角色`＋`@Voice`）」講對白。
2. 點擊生成；看到「要開始生成這 1 部影片嗎？這會消耗 X 點。」且已獲使用者授權時，點單次「**核准**」（不點「一律核准」）。
3. 以 `schedule`（每次 30–45 秒，**禁止使用 shell sleep**）等待生成完成，看到「在編輯器中開啟影片」後點進編輯器。
4. 依模型與方案下載（皆須逐鏡串行下載，不可同時升畫質；無反應時可用 `list_network_requests(resourceTypes=["media"])` 檢查網路串流）：
   - **`Omni 1.2 Flash`**：Google AI Plus / Pro / Ultra 方案點「下載媒體」→ 選 **`1080p 已提升畫質`**（免費方案最高 `720p`）。
   - **`Veo 3.1 - Lite`**：點擊下載原生 **`720p`** 影片。
5. 歸檔並驗證 MP4（`collect` 僅驗證視訊並回報 `audio_streams` 音軌數，**零音軌影片一樣會歸檔**；若本鏡應有聲音，務必確認 `audio_streams >= 1` 並**人工實際聽審發音與咬字**）：
   ```powershell
   python flow/flow_stage.py collect --file "$env:USERPROFILE\Downloads\<剛下載的檔名>.mp4" --out <鏡頭資料夾>/flow_raw.mp4
   python flow/flow_stage.py clean
   ```
6. 若該鏡台詞被切斷、念錯或出現多餘人物／變形，重抽該鏡（可微調提示詞或重試）直到單鏡畫面與聲音皆合格，**預設不使用本機 ComfyUI / cosy_vc / Ming-3.0-TTS 重配**。

---

## 4. 第三階段：純 `ffmpeg` 成片組裝與自審

1. 所有鏡頭歸檔為 `<work_dir>/<shot_id>/flow_raw.mp4` 後，執行純 `ffmpeg` 組裝（注意：`assemble_flow.py` 目前固定輸出橫式 **1920×1080 @ 24fps**、−16 LUFS 響度正規化、燒錄字幕與產出 `review_1fps.jpg`；若為 `9:16` 直式生成內容，需自行調整組裝腳本的縮放與字幕版面）：
   ```powershell
   python pipeline/template_flow/assemble_flow.py <shots.json> --work-dir <work_dir> --out-dir <out_dir>
   ```
2. 執行成片自審：
   ```powershell
   tools\preflight.cmd check <out_dir>\<片名>_1080p.mp4
   ```
   並逐格檢視 `review_1fps.jpg` 與實播確認畫面、聲音、字幕同步無誤後再交片。
