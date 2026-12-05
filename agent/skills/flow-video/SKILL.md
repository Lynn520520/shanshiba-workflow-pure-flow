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

## 2. 第一階段：使用 Google Flow 生成圖片（角色定妝／場景母版／首幀／封面）

1. 在 Flow 提示詞面板切換至**圖像模式**（如 `Nano Banana 2.1` / Flow 圖像模型）。
2. 點開設定確認：
   - 顯示比例：`16:9`（橫式）或 `9:16`（直式）
   - 生成結果數量：強制鎖定 **`x 1`**（非常重要，預設常為 `x 2`）
   - 生成前需確認：`一律`
3. **建立角色與場景一致性**：
   - 先生成主角定妝照與關鍵場景母版。
   - 生成後續鏡頭首幀時，直接在專案媒體庫選取先前產出的角色定妝／場景圖片作為參考圖（或用 `python flow/flow_stage.py stage <本地圖片>` 中轉至系統暫存目錄後透過 `upload_file` 上傳），再填寫首幀描述。
   - 動作鏡的首幀只畫「動作開始前」的單一姿勢，避免畫面被切分成上下／左右兩格。
4. 點擊生成，取得使用者授權後點單次「**核准**」。
5. 生成完成後於右側／清單人工或截圖確認畫質、手腳與文字（避免亂碼字）；確認可用後即可直接在專案媒體庫留存給下一階段使用，或下載保存至 `first/<shot_id>.png`。

---

## 3. 第二階段：使用 Google Flow 生成影片與原生聲音（對白・旁白・音效）

1. 在 Flow 提示詞面板切換至**影片模式**，點開設定鎖定：
   - 模型：`Omni 1.2 Flash`（預設）或 `Veo 3.1 - Lite`
   - 顯示比例：與首幀一致（`16:9` 或 `9:16`）
   - 生成結果數量：強制鎖定 **`x 1`**
   - 生成前需確認：`一律`
2. **掛載首幀圖片**：
   - 若首幀已在同一個 Flow 專案媒體庫中：點「在提示詞輸入框新增素材」→ 點選該張首幀圖 →「新增至提示詞」。
   - 若首幀在本機檔案：先執行中轉避免 `chrome-devtools-mcp` 路徑限制：
     ```powershell
     python flow/flow_stage.py stage <首幀路徑>
     ```
     對「上傳媒體」呼叫 `upload_file` 傳入暫存路徑，`take_snapshot` 確認進度到達 `100%`。
   - **選圖防呆**：當專案媒體庫已有舊圖時，新圖上傳完右側預覽仍可能停在舊圖；**務必先在素材清單顯式點擊剛上傳的新檔名確認選取，再點「新增至提示詞」**。
3. **檢查台詞長度**：
   - `Omni 1.2 Flash` 預設輸出 **4 秒**，對白或旁白建議控制在 **10–12 個中文字以內**；送件前執行：
     ```powershell
     python flow/flow_stage.py check-lines <shots.json>
     ```
4. **撰寫含原生聲音的提示詞（`fill`）**：
   - 明確寫出：`Create 1 video (16:9, Omni 1.2 Flash, 4 seconds) using the attached image as the starting frame:`＋鏡頭景別與動作＋聲音指示＋限制句 `no new people appear, no extra text, no cuts`。
   - **露嘴對白**：寫清楚台灣口音國語、說話情緒、說完微停閉嘴，例：`speaks cheerfully in natural Taiwanese Mandarin: 「同學們，這題其實很簡單！」 then closes mouth gently.`
   - **旁白／不露嘴鏡頭**：若本鏡不露臉但需要聲音，直接在提示詞指定由 Flow 生成乾淨旁白與環境音，例：`An off-screen Taiwanese Mandarin narrator speaks calmly and clearly: 「把複雜步驟拆成三塊就懂了。」 Subtle classroom chalk sound and ambient room tone, nobody on screen speaks.`
   - **純音效空景**：明確描述環境聲與動作音，並註明 `no spoken dialogue`。
5. 點擊生成；看到「要開始生成這 1 部影片嗎？這會消耗 X 點。」且已獲使用者授權時，點單次「**核准**」（不點「一律核准」）。
6. 以 `schedule`（每次 30–45 秒，**禁止使用 shell sleep**）等待生成完成，看到「在編輯器中開啟影片」後點進編輯器。
7. 點「下載媒體」→ 選 **`1080p 已提升畫質`**（需逐鏡串行下載，不可同時升畫質；無反應時可用 `list_network_requests(resourceTypes=["media"])` 檢查網路串流）。
8. 歸檔並驗證 MP4（確認視訊與音訊串流皆完整）：
   ```powershell
   python flow/flow_stage.py collect --file "$env:USERPROFILE\Downloads\<剛下載的檔名>.mp4" --out <鏡頭資料夾>/flow_raw.mp4
   python flow/flow_stage.py clean
   ```
9. 若該鏡台詞被切斷、念錯或出現多餘人物／變形，重抽該鏡（可微調提示詞或重試）直到單鏡畫面與聲音皆合格，**不使用本機 ComfyUI / cosy_vc / Ming-3.0-TTS 重配**。

---

## 4. 第三階段：純 `ffmpeg` 成片組裝與自審

1. 所有鏡頭歸檔為 `<work_dir>/<shot_id>/flow_raw.mp4` 後，執行純 `ffmpeg` 組裝（統一 1920×1080 @ 24fps、−16 LUFS 響度正規化、燒錄字幕、輸出 1080p 成片／720p 手機版／`review_1fps.jpg` 審查總表）：
   ```powershell
   python pipeline/template_flow/assemble_flow.py <shots.json> --work-dir <work_dir> --out-dir <out_dir>
   ```
2. 執行成片自審：
   ```powershell
   tools\preflight.cmd check <out_dir>\<片名>_1080p.mp4
   ```
   並逐格檢視 `review_1fps.jpg` 與實播確認畫面、聲音、字幕同步無誤後再交片。
