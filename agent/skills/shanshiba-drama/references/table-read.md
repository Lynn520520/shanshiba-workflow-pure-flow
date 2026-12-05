# 生成前試映：16 宮格分鏡草圖＋文字讀本

> 目的：在首幀與 H3 之前，先讓使用者**看到故事、跟著字幕讀一遍節奏**，抓出「節奏太快」「轉折沒交代」「片長超標」。
> **2026-10-23 起讀本只給文字、不先做 TTS**：台詞之後由 H3 拿角色參考音自己念（`docs/02` §6），讀本聲音用不到成片裡；片長與每鏡 H3 長度改用字數估。要先「聽」一遍才做 TTS 讀本（第 5 節）。
> 試映素材只給使用者內部看，不上片。檔案放 `<片資料夾>/preview/`：`shots.json`、`storyboard_<k>.png`、`storyboard_<k>_label.png`、`讀本_timeline.json`、`讀本試映.mp4`。
> 原頻道實測：一支 27 鏡的 Shorts，草圖約 3 分鐘、組成試映影片 1 分鐘；使用者看完把 99.7 秒刪到 88.6 秒才進首幀。

## 0. 先把鏡表寫成 `preview/shots.json`

兩支工具共用同一份檔案（欄位說明也在兩支工具的開頭）：

```json
{
  "cast": "Characters (keep consistent across panels): TEACHER = ...; KID = ...",
  "shots": [
    {"id": "S01", "sec": 3, "panel": "extreme close-up: a boy thrusts a phone at the camera",
     "lines": [{"text": "老師！颱風轉過來了！", "caption": "阿福：老師！颱風轉過來了！"}]},
    {"id": "S02", "sec": 2.5, "panel": "the whole class jumps up cheering",
     "lines": [{"caption": "（全班歡呼）喔——！"}]}
  ],
  "end_card": "你的頻道名"
}
```

- `panel`：給草圖用的一句英文畫面描述（誰、在哪、做什麼、景別）。
- `lines`：`text`＝角色要念的字（不含說話者，之後 H3 spec 的台詞一字不差照抄）；`caption`＝試映畫面的字幕。群眾聲、音效、字卡說明只寫 `caption`。
- `sec`：鏡表秒數。

## 1. 16 宮格分鏡草圖（`tools/make_storyboard.py`）

```
python tools/make_storyboard.py <片資料夾>/preview/shots.json
```

- 每 16 鏡一張 4×4（27 鏡就是 2 張），多張同時生成。用 `tools/img25.py`（OpenAI Image 2.5，要 `OPENAI_API_KEY`）。沒有金鑰就跳過草圖，第 2 步的試映影片會只有字幕（片長估法不變）。
- 提示詞是「鉛筆草圖＋淡水彩、每格一鏡」，**不叫模型在格子裡寫字**（會寫錯）；畫好後用 PIL 在每格左上角疊鏡號。
- **不附角色參考圖**——只看故事順序與構圖，不驗角色像不像。交給使用者時要說明「這是看節奏用的草圖，不是首幀」。

## 2. 組成文字讀本試映（`tools/assemble_read.py`）

```
python tools/assemble_read.py <片資料夾>/preview/shots.json
```

- 照鏡表排時間軸 → `讀本試映.mp4`（草圖或純字幕一格一格切換、下方是字幕；**靜音**，每句照一般語速每秒 4 字停留）＋`讀本_timeline.json`（每鏡起訖秒數、台詞字數 `chars`）。
- **Google Flow 鏡長控制**：Flow 預設單鏡為 **4 秒**，因此每鏡台詞建議控制在 **10–12 個中文字以內**（開拍前用 `python flow/flow_stage.py check-lines` 檢查）。超過 12 字的長句要拆鏡或精簡。
- 回報：**估計總長 vs 目標**、最長的三鏡、超出 12 字建議上限的鏡。

## 3. 給使用者的試映包

- 試映影片＋草圖＋一張表（鏡號／估計秒數／台詞），標出你自己覺得可能太快、沒講白的地方，請使用者看的時候特別注意。
- 說明：這是文字讀本，沒有聲音；語氣、停頓等 Google Flow 生成出來再看，念錯或切尾的句子直接在 Flow 調整提示詞重抽。
- 超長就**刪台詞或併鏡**，不要加速。使用者說「通過」才進 Flow 首幀與生成。

## 4. 之後的聲音流程（純 Google Flow 原生生成）

- 本版本**已暫停所有本機 ComfyUI 與本機配音／換聲工具（Ming-3.0-TTS、cosy_vc、BreezyVoice）**。
- 所有露嘴對白、鏡頭外旁白與環境音效皆寫入 Google Flow 提示詞，由 Flow 原生生成；台詞明確標示「台灣口音國語」並控制在 ≤ 12 字內。
- 若單鏡生成後發現念錯字、吞字或口音跑掉，直接修改該鏡台詞說法或微調提示詞於 Google Flow 重抽。
