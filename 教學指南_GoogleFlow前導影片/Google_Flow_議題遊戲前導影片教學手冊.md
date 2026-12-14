# 用 Google Flow 製作「議題遊戲前導介紹影片」學生實作手冊

> **示範範例**：《60元之後》誰來買單？（碧海島・紙雕微縮劇場版，全長約 1 分 10 秒，17 個鏡頭）  
> **適用對象**：議題式桌遊／角色扮演遊戲設計課程學生（**全程不需寫程式，只需瀏覽器開啟 Google Flow ＋ 免費剪輯軟體**）  
> **官方工具網址**：[https://flow.google.com/](https://flow.google.com/)（版本基準：**2026 年 12 月最新版**）

---

## 認識 Google Flow：它能做什麼？在 Google 生態系是什麼定位？

如果你是第一次使用 **Google Flow**（`flow.google.com`，提供網頁桌面版與 iOS / Android App），可以把它理解成 **Google 官方的「AI 視聽製片廠」**。它把 Google DeepMind 最新的生圖、生影、角色一致性、語音系統與鏡頭延伸工具整合在同一個工作區裡，讓創作者不需要寫程式就能從頭到尾完成一部短片。

### 1. Google 三大創作工具的生態系分工（100% 純 Google 課堂流）

| 工具 | 角色定位 | 在本專題中的任務 |
|:---|:---|:---|
| **Gemini**（`gemini.google.com`） | **文字與企劃大腦** | 發想議題衝突、覆蓋四大遊戲支柱，產出 16–17 鏡分鏡表與英文提示詞 |
| **Google Flow**（`flow.google.com`） | **AI 視聽製片廠** | 用 `Nano Banana 3` 建角色與首幀圖，用 `Omni 1.2 Flash` 綁台灣腔語音產出 4–10 秒影片 |
| **Google Vids**（`vids.new`） | **雲端剪輯與收尾** | 免裝軟體！匯入 Flow 片段，疊加片頭標題、角色字卡、統一配樂與片尾投票卡並匯出 MP4 |

### 2. Google Flow 最新模型陣容（2026 年 12 月最新版）

- **圖片生成／角色定妝 — `Nano Banana 3`（2026/12/08 剛發布）**：
  - Google 最新一代精準生圖與編修模型，支援**物件級局部修改**、**RGBA 透明背景與分層 SVG 匯出（含可編輯文字）**，並支援多達 14 張參考圖維持角色與畫風一致。（若部分帳號介面仍顯示 `Nano Banana Pro` 亦可通用）
- **說話與旁白影片 — `Omni 1.2 Flash`**：
  - 目前唯一支援在「影片 → 素材（Ingredients）」模式同時掛載 **`@角色` ＋ `@語音`** 的主力模型，片長滑桿可調 **4 / 8 / 10 秒（最高 15 秒）**，支援 `16:9` 與 `9:16`。
- **無對白空景／轉場影片 — `Veo 3.1 - Lite`**：
  - 支援 **4 / 6 / 8 秒**（素材模式固定 8 秒且無 `@語音`），適合「影片 → 影格（Frames）」首尾幀運鏡。
  - *(註：舊版 `Veo 3.1 Fast`、`Veo 3.1 Quality` 與 `Omni 1.1` 已於 2026 年 12 月 5 日從 Google Flow 退場。)*
- **點數與安全機制**：採點數制（免費用戶有每日免費額度；高畫質 1080p/4K 與大量點數需 Google AI Plus / Pro / Ultra 訂閱），所有生成影片皆內建 **SynthID** 數位浮水印。

---

## 課前必看：4 條不浪費點數的黃金守則

在 Google Flow 中，**「建立角色」與「生成圖片」通常是 0 點數**，但**每次「生成影片」都會扣點**！請務必遵守以下四條守則：

1. **永遠鎖定 `x 1`**：Flow 切換模式時常常預設 `x 2`（一次生成 2 支扣雙倍點數），每次送出前眼睛一定要先看右下角是不是 **`x 1`**。
2. **先審圖，再開拍**：先用 0 點數的「圖片模式」生成每一鏡的首幀，確認沒有多餘手指、臉沒歪、沒有亂碼字之後，才進影片模式。
3. **短鏡節奏 `4 Sec` ＋ 台詞 `≤ 12 字`**：每支影片設 **4 秒**，人物講話台詞控制在 **12 個中文字以內**（例如：`這片海，快撐不住了。` 共 9 字），才不會話沒講完就被卡掉。
4. **關掉 AI 內建配樂**：在每個影片提示詞最後加上 `no background music, no subtitles`，全部鏡頭下載後再進剪輯軟體放進**同一首背景音樂**，全片情緒才不會東拼西湊！

---

## 整體兩階段工作流：先企劃，再出片

很多同學一開始會搞混「Gemini」跟「Google Flow」各自要做什麼。請記住這個黃金分工：

1. **工具 ①：Gemini（寫分鏡表）**：先把你的遊戲名稱、議題衝突、3–4 位角色填進「分鏡表企劃指令」，貼到 [Gemini](https://gemini.google.com/) 生成一份完整的 **16–17 鏡分鏡表**（含每鏡畫面、台詞、角色與模式建議）。
2. **工具 ②：Google Flow（產出圖片與影片）**：拿著分鏡表，到 [Google Flow](https://flow.google.com/) 依序建角色 → 產首幀圖片 → 用對應模式生成影片與台灣腔語音 → 進剪輯軟體合成。

> 💡 互動網頁版（`index.html`）已內建**「工具 ① 分鏡表企劃產生器」**與**「工具 ② Google Flow 影片 Prompt 產生器」**，可直接勾選視覺風格、秒數與比例後一鍵複製！

---

## 步驟零：用 Gemini 生成「四幕式分鏡表企劃」

打開 [Gemini](https://gemini.google.com/)，將下方指令中的 `[括號內容]` 替換成你的遊戲設定並送出：

```text
請擔任「議題式桌遊／角色扮演遊戲」前導影片導演，幫我規劃一支約 60～70 秒、共 16～17 個鏡頭的四幕式前導影片分鏡表（繁體中文），後續我要直接在 Google Flow 逐鏡生成圖片與影片。

【遊戲基本資料】
- 遊戲名稱：[你的遊戲名稱]
- 畫面比例：[16:9 橫式 / 9:16 直式]
- 單鏡預設片長：[4 秒 / 8 秒 / 10 秒]（對應台詞上限：4秒≤12字、8秒≤26字、10秒≤34字）
- 全片視覺風格：[例如：手工瓦楞紙雕微縮模型、吉卜力感溫柔手繪動畫]
- 場景與核心衝突：[一句話說明地點與政策／資源矛盾]
- 出場角色與立場（3～4位）：
  1. [角色A｜立場]
  2. [角色B｜立場]
  3. [角色C｜立場]

【輸出要求】
1. 依「第一幕：引入與危機（鏡01-04）→ 第二幕：拋出政策衝突（鏡05-06）→ 第三幕：多方角色表態（鏡07-10）→ 第四幕：快剪交鋒、核心提問與邀請投票（鏡11-17）」輸出表格。
2. 表格欄位須包含：鏡號、幕次、建議片長、Google Flow 模式（素材模式+語音 / 影格模式無對白 / 後製字卡）、畫面描述（含景別與動作方向）、角色字卡／標題文字、台詞或旁白（嚴格遵守單鏡字數上限）。
3. 最後額外列出：本片需要在 Google Flow「角色頁」預先建立的固定角色與旁白清單。
```

---

## 示範專案結構解析：《碧海島》4 幕劇本法

同學設計自己的議題遊戲前導片時，可以直接套用這個「**60–70 秒四幕結構**」：

| 幕次 | 鏡號 | 任務目標 | 《碧海島》示範內容 |
|:---:|:---:|:---|:---|
| **第一幕：引入與危機** | 鏡 01–04 | 帶觀眾看世界觀、疊加遊戲標題，點出問題危機 | 全島空拍（疊片頭標題）→ 百萬人登島 → 海灘塞車與垃圾掉進海裡 → 志工小嶼感嘆「這片海，快撐不住了。」 |
| **第二幕：拋出政策衝突** | 鏡 05–06 | 丟出一個看似合理、卻引發爭議的政策或規則 | 布告欄公告「60元」→ 島民剪影議論「政府宣布，收六十元！」 |
| **第三幕：多方角色表態** | 鏡 07–10 | 讓 3–4 位不同利益立場的角色輪流說出心聲（加角色字卡） | 民宿業者阿海（擔心沒客人）、大學生遊客（質疑憑什麼收錢）、在地阿嬤（只希望安靜）、志工小嶼（質疑 60 元夠嗎） |
| **第四幕：交鋒與邀請投票** | 鏡 11–17 | 快速節奏交鋒 → 溫柔收斂核心提問 → 邀請玩家選立場 | 鏡 11 五格快剪 → 黃昏海龜與全島夜色提問 → 立場選項卡 → 行動號召卡 → 最終標題＋邀請一起玩 |

---

## 步驟一：建立新專案與設定視覺風格

1. 打開 [https://flow.google.com/](https://flow.google.com/) 並登入 Google 帳號。
2. 點擊建立新專案，將專案命名為你的遊戲名稱（例如：`碧海島_Papercraft`）。
3. **決定全片統一視覺風格（超重要！）**：
   - 在寫任何提示詞前，全組要先約定一組「**風格前綴（Style Prefix）**」，之後每一鏡都貼上同一段風格描述，畫面才不會一鏡 2D、一鏡 3D。
   - **常用推薦視覺風格（可混搭多選 1–3 項）**：
     - **手工瓦楞紙雕微縮模型**：`Tactile cardboard papercraft stop-motion miniature diorama, layered corrugated kraft paper, warm studio macro lighting, shallow depth of field`
     - **黏土定格動畫**：`Handcrafted polymer claymation stop-motion animation, visible subtle fingerprints, soft warm miniature studio lighting`
     - **溫暖繪本水彩**：`Warm storybook watercolor and gouache illustration, textured cold-press paper grain, soft sunlit lighting`
     - **吉卜力感手繪動畫**：`Lush nostalgic hand-drawn anime film style, painterly background art, warm afternoon sunlight, gentle atmospheric depth`
     - **台灣懷舊 2.5D 剪紙**：`Taiwanese nostalgic layered paper-cut 2.5D shadowbox art, warm tungsten glow, subtle depth shadows`
     - **電影寫實微距（大光圈）**：`Cinematic macro photography, 85mm f/1.2 shallow depth of field, warm golden hour amber lighting, natural film grain`
     - **低多邊形 Low-Poly 3D**：`Stylized low-poly 3D miniature world, soft pastel color palette, clean ambient occlusion, playful diorama lighting`
     - **木刻版畫／粉彩繪本**：`Textured pastel and woodblock print illustration style, warm earthy tones, tactile grain`
     - **復古台灣街景插畫**：`Retro Taiwanese illustration aesthetic, warm neon and sunset tones, subtle halftone paper texture`
   - **地理／造型提醒**：若要做台灣離島或特定地景，記得避開過度像「台灣本島番薯形狀」的輪廓，改明確描述「圓潤火山小島、白色燈塔、L 型小漁港」等具體特徵。

---

## 步驟二：建立角色與綁定「台灣腔固定語音」（0 點）

想讓同一個角色在不同鏡頭裡**長相一樣、聲音也一樣**，一定要先做這一步！

| 實際介面：`New character` 與 `Nano Banana 3` | 重點標註：綁定台灣腔固定語音 |
| :---: | :---: |
| ![Google Flow 最新建立角色實際介面](images/real_01_character_model.png) | ![建立角色與綁定語音操作介面](images/ui_01_character_voice.png) |

1. 點擊左側選單 **`Characters（角色）` → `New Character（新角色）`**。
2. 模型選最新預設的 **`Nano Banana 3`**（同選單另有 `Nano Banana 2.1` 與 `Nano Banana 2 Lite`，0 點數）。
3. **撰寫角色定妝提示詞**：採「胸上特寫＋暖色光」，避免冷灰棚拍感。
   - 範例（小嶼）：`22-year-old Taiwanese marine volunteer cardboard papercraft puppet, beige straw hat, olive green vest, holding a mini kraft clipboard, 85mm f/1.2 warm amber studio lighting.`
4. 點擊 **`選取語音（Select Voice）`**：
   - 挑選合適的基礎音色（男／女、青年／長輩）。
   - 在 **`自訂風格（Custom Style）`** 務必填入腔調指示，例如：
     `台灣台北國語腔調，咬字自然親切，不帶捲舌兒化音，語氣誠懇微帶擔憂。`
   - 在 **`對話範例（Sample Dialogue）`** 輸入一句台詞試聽，確認不是中國捲舌腔後，點擊 **`新增至角色`**。
5. **別忘了「畫外旁白」**：如果影片有旁白（像《碧海島》鏡 02、06、12、13），也可以用同樣方式建一組固定的「旁白語音」，全片旁白才會是同一個人！

---

## 步驟三：用「圖片模式」先生成各鏡首幀並審圖（0 點）

![圖片模式設定與掛載角色介面](images/ui_02_image_mode.png)

1. 切換底部提示詞欄右側的設定鈕（**`Settings`**）：
   - 模式選 **`Image（圖片）`**
   - 比例依發布平台選擇：**`16:9 橫式（Landscape）`**（適合課堂投影、簡報、YouTube）或 **`9:16 直式（Portrait）`**（適合手機 Reels / Shorts / TikTok）。**同一支影片的所有圖片與影片比例必須一致！**
   - 模型選 **`Nano Banana 3`**
   - 數量**強制改為 `x 1`**！
2. 點擊左下角 **`+ 新增素材`**，掛載剛建好的 **`@角色`**（若該鏡無人物，可不掛角色直接描述場景）。
3. 貼上「風格前綴 ＋ 本鏡畫面描述」，並在結尾加上防錯字指令：
   ```text
   no text, no words, no captions, no watermark
   ```
4. 生成後**逐張檢查**：
   - 人物手腳數量是否正常？表情符合台詞情緒嗎？
   - 場景物件有沒有莫名出現英文亂碼看板？
   - 不滿意就微調文字免費重抽，**全部過關再進入下一步**！

---

## 步驟四：用「影片模式」生成動態與聲音（秒數、比例與雙策略）

### 先看規格：Google Flow 支援的影片秒數與比例

| 項目 | `Omni 1.2 Flash`（推薦首選） | `Veo 3.1 - Lite` |
|:---|:---|:---|
| **支援秒數** | 滑桿可調 **`4 秒`、`8 秒`、`10 秒`**（最高可至 `15 秒`） | 支援 **`4、6 或 8 秒`**（素材模式固定 `8 秒`） |
| **建議台詞上限** | **4 秒** `≤ 12 字` ／ **8 秒** `≤ 26 字` ／ **10 秒** `≤ 34 字` | 無 `@語音` 功能 |
| **是否支援 `@語音`** | **支援**（僅限「影片 → 素材」模式） | 官方未列 `@語音` |
| **畫面比例** | 支援 **`16:9` 橫式（Landscape）** 與 **`9:16` 直式（Portrait）** | 支援 **`16:9`** 與 **`9:16`** |

> 💡 **為什麼預設推薦 `4 秒`？** 4 秒鏡頭在實測中口型最穩、點數最省、也最不容易冒出多餘動作；若角色需要講完一句 20 字左右的完整立場，再將同一鏡調成 **`8 秒`** 或 **`10 秒`** 即可。

![Google Flow 最新影片設定面板實際截圖](images/real_02_video_settings.png)

> **實際介面重點**：打開底部設定面板後，依序可看到 `Image / Video`、`Frames / Ingredients`、`16:9 / 9:16`、模型下拉（`Omni 1.2 Flash` / `Veo 3.1 - Lite`）、`360p / 720p`、`Length` 秒數滑桿，以及 `x1 / x2 / x3 / x4`（系統常預設 `x2`，務必點回 `x1`）。

在 Google Flow 中，影片模式有兩種截然不同的做法。**選錯模式會無法說話或畫面亂飄**，請依鏡頭性質二選一：

### 策略 A：人物開口講話 / 畫外旁白 → 用「影片 → 素材（Ingredients）」

> **為什麼？** Google Flow 官方只有 **`Omni 1.2 Flash` ＋ `素材（Ingredients）` 模式**支援同時掛載 **`@角色` ＋ `@語音`**！

![影片素材模式設定介面](images/ui_03_video_ingredients.png)

1. 打開 `Settings`：
   - 模式選 **`Video（影片）` → `Ingredients（素材）`**
   - 比例選 **`16:9`（Landscape）** 或 **`9:16`（Portrait）**（需與步驟三圖片相同）
   - 模型選 **`Omni 1.2 Flash`**
   - 片長滑桿拉到 **`4 Sec`**（或依台詞長度選擇 **`8 Sec` / `10 Sec`**）
   - 數量鎖定 **`x 1`**（解析度練習測試可用 `360p`，正式交片建議 `720p` 或 `1080p`）
2. 點左下 **`+ 新增素材`**：同時選入 **`@角色圖`**（或場景圖）與 **`@對應語音`**。
3. **提示詞黃金結構**（時間窗依所選秒數調整：4 秒填 `0.2s–3.2s`、8 秒填 `0.3s–7.0s`、10 秒填 `0.3s–8.8s`）：
   ```text
   [本鏡風格與場景動作描述]. Speaks clearly in authentic Taipei Taiwan Mandarin accent (non-retroflex, no Beijing erhua) starting at 0.2 seconds and finishing completely before 3.2 seconds: "你的台詞（4秒≤12字 / 8秒≤26字 / 10秒≤34字）". Close crisp vocal audio, subtle ambient sound, absolutely no background music, strictly without any burned-in subtitles or on-screen text, no new people appear, no cuts.
   ```

---

### 策略 B：無對白空景 / 精準控制動作方向 → 用「影片 → 影格（Frames）」

![影片影格模式設定介面](images/ui_04_video_frames.png)

1. 打開 `Settings`：模式選 **`Video（影片）` → `Frames（影格）`**、片長 **`4 Sec`**、數量 **`x 1`**。
2. 點擊 **`Start（開始）`** 槽位，選入步驟三已審過的首幀圖（若要做兩張圖之間的轉場，可再放 `End` 尾幀圖）。
3. **實戰踩雷提醒（以《碧海島》鏡 03 與鏡 09 為例）**：
   - **方向寫清楚**：若不寫方向，AI 可能會讓海浪把垃圾「沖回岸上」或讓機車「倒退行駛」！務必寫出 `tumbles DOWNHILL from the sandy beach straight INTO the ocean waves below (never washing onto the beach)` 或 `scooters drive strictly forward`。
   - **禁止開口與配樂**：結尾務必加上 `nobody speaks, no spoken dialogue, soft ambient foley only, strictly no background music, no subtitles`。

| 實際成品：鏡 03 垃圾往海裡滾落 | 實際成品：鏡 09 阿嬤與同向機車 |
| :---: | :---: |
| ![鏡03實際成品](images/demo_03_trash.png) | ![鏡09實際成品](images/demo_09_grandma.png) |

---

## 步驟五：下載影片與自我檢查

1. 影片生成完成後，點擊進編輯器，按右上角 **`Download media（下載媒體）`**。
2. 選擇 **`720p Upscaled`**（或 **`1080p 已提升畫質`**），依序下載並重新命名為 `01.mp4`、`02.mp4`……`14.mp4`。
3. 打開每支影片實播聽聲音：台詞有沒有被切掉？有沒有念錯字？畫面有沒有突然冒出路人？有問題就單獨重抽那一鏡即可。

---

## 步驟六：用 Google Vids（`vids.new`）剪輯整合、加字卡、統一背景音樂

為了達成 **100% 純 Google 生態系（Gemini → Google Flow → Google Vids）**，學生不需安裝任何第三方剪輯軟體！直接在電腦瀏覽器開啟 **[`vids.new`](https://vids.new/)**（個人 `@gmail.com` 與學校 Workspace 教育版皆可；若學校網域被停用，請改用個人 Gmail），將 `01.mp4`～`14.mp4` 依三層概念組裝並匯出 MP4：

![下載與剪輯時間軸配置圖](images/ui_05_download_assemble.png)

1. **片頭遊戲標題（疊加在鏡 01）**：
   - 在鏡 01 第 0–3.5 秒上方放入遊戲標題文字（例：**`《60元之後》誰來買單？`**），加上進場淡入動畫，3 秒後淡出露出完整島嶼模型。
2. **人物繁體中文角色字卡（鏡 04、07、08、09、10）**：
   - 在主要角色說話時，於**左上角安全區**放上角色名牌文字框（如 `小嶼｜生態志工`、`阿海｜民宿業者`、`大學生遊客`、`阿嬤｜在地居民`），避開人臉與底部字幕，並與鏡頭切換對齊、不要提前閃到前一鏡。
3. **省點數絕招 — 鏡 11「節奏快剪」**：
   - 衝突高潮不用花錢重生成！在 Google Vids 複製前面 `05`、`07`、`08`、`09`、`10` 片段，裁切成每段 **`1～1.5 秒`** 接在一起，馬上就有節奏感。（若想做 `0.6 秒` 極細卡點快剪，也可用 CapCut / Clipchamp 當備選工具。）
4. **統一背景音樂**：
   - 從 Google Vids 內建免版稅音樂庫挑**一條溫馨純音樂**貫穿全片（或上傳自備音檔）；在有人講話的區段把背景音樂音量調低，無人說話的空景恢復正常音量。
5. **片尾立場投票卡 ＋ 邀請一起玩結尾卡（鏡 15–17）**：
   - 在 Vids 最後新增三個全螢幕圖卡／文字場景：**第 1 回合立場投票（A/B/C/D）** → **行動號召（準備投票）** → **最終遊戲標題＋「邀請你一起來玩！」字卡**，最後點擊匯出為 **MP4** 交作業！

| 片頭標題 Fade-in + Zoom-out | 鏡 04 小嶼角色字卡 | 片尾標題＋邀請一起玩 |
| :---: | :---: | :---: |
| ![片頭示範](images/demo_01_title.png) | ![小嶼角色字卡](images/demo_04_xiaoyu.png) | ![片尾邀請卡](images/demo_17_ending.png) |

---

## 附錄：《碧海島》可直接套用的 Prompt 範本庫

### 1. 鏡 01（影格模式｜全島空拍）
> Tactile cardboard papercraft stop-motion miniature diorama (based on the start frame). Gentle macro aerial orbit over the compact Green Island-shaped layered corrugated cardboard island. Multi-layered teal and indigo cut-paper ocean waves sway softly; tiny paper sea turtles glide above coral reefs in warm amber studio lighting. Nobody speaks, no spoken dialogue, soft ocean waves only, strictly no background music, no captions.

### 2. 鏡 04（素材模式｜小嶼說話，掛載 `@小嶼` + `@小嶼語音`）
> Tactile cardboard papercraft stop-motion miniature diorama (based on attached character). On a layered cardboard intertidal reef beside coral and sea urchin props, the marine volunteer paper puppet crouches holding her mini kraft clipboard, looking worriedly at the water. Speaks clearly in authentic Taipei Taiwan Mandarin accent starting at 0.2 seconds and finishing completely before 3.2 seconds: "這片海，快撐不住了。" Close clear vocal audio, gentle ocean breeze, absolutely no background music, no subtitles, no new people appear.

### 3. 鏡 07（素材模式｜阿海民宿老闆，掛載 `@阿海` + `@阿海語音`）
> Tactile cardboard papercraft stop-motion miniature diorama (based on attached character). Inside a warm wooden cardboard guesthouse reception lit by a glowing yellow paper desk lamp, the guesthouse owner paper puppet holds his ledger and shakes his head helplessly. Speaks in authentic Taipei Taiwan Mandarin accent starting at 0.2 seconds and finishing before 3.2 seconds: "再收費，客人還來嗎？" Close clear vocal audio, absolutely no background music, no subtitles, no new people appear.
