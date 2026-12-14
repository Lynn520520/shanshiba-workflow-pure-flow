---
name: issue-game-intro-video
description: Turn social issue game concepts (story background, characters, gameplay flow, and game objectives) into an engaging, natural spoken 1-3 character intro/trailer video script aligned with Google Flow (Dec 2026: Nano Banana 3, Omni 1.2 Flash Ingredients+@Voice vs Frames, 4s/8s/10s pacing) and Google Vids post-production. Use whenever the user says "啟動議題遊戲前導影片", "製作議題遊戲前導影片", or asks to convert an issue game design document into a trailer script, storyboard prompts, Google Flow prompts, and a Google Doc.
---

# Issue Game Intro Video Workflow (議題遊戲前導影片 v2｜對齊 2026/12 Google Flow + Google Vids)

Convert social issue game design briefs (covering **story background, characters, gameplay flow, and game objectives**) into a compelling, emotionally resonant, **natural spoken-style** 1–3 character intro/trailer script (like a movie trailer, never a dry rulebook), recommend **3 tailored visual styles**, generate cross-panel consistent **`Nano Banana 3`** image prompts and **dual-strategy Google Flow video prompts** (`Ingredients` with `@Character` + `@Voice` for dialogue/narration; `Frames` with `nobody speaks` for silent/motion shots), and optionally export a portrait-friendly Google Docs storyboard card file.

## When to Use

* The user invokes `啟動議題遊戲前導影片`, `製作議題遊戲前導影片`, or `議題遊戲前導影片`.
* The user provides an issue game concept or design brief (story world, characters, gameplay rules/flow, game goals) and wants a trailer script, visual style recommendations, Google Flow prompts, and/or a Google Docs storyboard.

## Workflow Steps

### Step 0: Audience Language, Duration, Aspect Ratio & 3 Tailored Style Ideas

Before generating any script or storyboard, verify:
1. **Spoken Language & Target Players (配音語言與目標玩家)**：Confirm **Traditional Chinese (Taiwan Mandarin, 台灣台北國語腔調)**, **English**, or **Bilingual**, plus audience age/context.
2. **Aspect Ratio & Shot Duration (畫面比例與預設片長)**：
   * Aspect ratio: **`16:9` Landscape** (classroom projection / YouTube) or **`9:16` Portrait** (Reels / Shorts).
   * Default shot length: **`4s` (recommended, 1 short sentence ≤ 12 Chinese chars / ≤ 7 English words, lowest credit cost & cleanest lip-sync)** or **`8s` (max 2 short simple sentences ≤ 26 Chinese chars / ≤ 14 English words)**.
3. **Visual / Video Style Selection (自動推薦 3 種視覺風格)**：If the user hasn't picked a style, analyze the social issue and recommend **3 tailored styles** (e.g. 厚卡紙微縮紙雕、吉卜力感暖色手繪、定格黏土動畫、電影寫實微距), explaining how each amplifies the issue's emotion, and invite the user to pick one (or mix multiple).
4. **4 Core Issue Game Pillars (四大核心遊戲資訊)**：
   * **故事背景 (Story Background & Conflict)**
   * **登場人物 (Key Characters & Player Role — limit 1–3 speaking characters)**
   * **遊戲流程 (Gameplay Flow & Core Mechanics)**
   * **遊戲目標 (Game Objectives & Call to Action)**

If any of these are missing, ask concisely (and present the 3 style recommendations if the topic is known) before proceeding.

### Step 1: Natural Spoken Trailer Script (4-Pillar Arc + Character & Voice Roster)

* **Four-Pillar Narrative Arc (四幕結構，約 10–17 鏡、總長 60–70 秒)**：
  1. **第一幕｜故事背景與危機**：建立世界觀（第 1 鏡預留片頭標題淡入空間）、呈現問題危機。
  2. **第二幕｜拋出政策／規則衝突**：點出核心爭議或資源困境。
  3. **第三幕｜登場人物與遊戲流程**：1–3 位角色輪流表態（註明 **Google Vids 左上角繁中角色字卡文字**），帶出玩家要面對的抉擇機制。
  4. **第四幕｜節奏快剪、遊戲目標與邀請**：設計 1 鏡「**快剪片段（重用前面鏡頭、免重花 Flow 點數）**」→ 核心提問 → 立場投票選項卡與「邀請一起玩」結尾卡（於 Google Vids 後製）。
* **Character & Voice Roster (角色與台灣腔固定語音清單)**：
  * List every recurring character (and optional narrator) with their **verbatim fixed visual appearance descriptor** (hair/hat, outfit, prop, lighting) and **Taiwan Mandarin Voice Custom Style** (`台灣台北國語腔調，咬字自然親切，不帶捲舌兒化音`) to set up in Google Flow `Characters` (`Nano Banana 3`, 0 credits).
* **Natural Spoken Dialogue Rule (口語化真實對話 — 像電影預告，不像說明書)**：
  * Strict character/word cap per shot: **`4s` ≤ 12 Chinese chars (1 short sentence)**; **`8s` ≤ 26 Chinese chars (max 2 short simple sentences)**.

### Step 2: Dual-Strategy Google Flow Prompts (Aligned with Dec 2026 UI)

For each storyboard scene (`Scene 1` .. `Scene N`), output:
1. **Metadata**：`鏡號`、`幕次`、`片長 (4s/8s)`、`Flow 模式（素材 Ingredients / 影格 Frames / 後製字卡）`、`角色字卡文字`、`台詞 / 旁白`。
2. **Image Start-Frame Prompt (`Image` mode + `Nano Banana 3`, `x1`, 0 credits)**：
   * Unified art style prefix + verbatim fixed character/setting descriptor + `no text, no words, no captions, no watermark`.
3. **Google Flow Video Prompt (`x1` — ALWAYS warn user to switch `x2` → `x1`)**：
   * **Strategy A — Dialogue / Narration Shots (`Video` → `Ingredients` → `Omni 1.2 Flash` + `@Character` + `@Voice`)**：
     ```text
     [Unified Style], [16:9 widescreen / 9:16 portrait] ([4/8]-second clip, based on attached character). [Camera & visual action; non-speaking characters keep mouths closed]. Speaks clearly in authentic Taipei Taiwan Mandarin accent (non-retroflex, no Beijing erhua) starting at [0.2s/0.3s] and finishing completely before [3.2s/7.0s]: "[Dialogue]" Close clear vocal audio, soft ambient sound, absolutely no background music, strictly without any burned-in subtitles or on-screen text, no new people appear, no cuts.
     ```
   * **Strategy B — Silent / Motion-Controlled Shots (`Video` → `Frames` → `Omni 1.2 Flash` or `Veo 3.1 - Lite` + `Start` frame)**：
     ```text
     [Unified Style], [16:9 widescreen / 9:16 portrait] ([4/8]-second clip, based on the start frame). [Explicit physical motion direction, e.g., rolling downhill into the ocean, never backward]. Nobody speaks, no spoken dialogue, soft ambient foley only, strictly no background music, no captions, no on-screen text.
     ```

### Step 3: Post-Production Handoff (Google Vids `vids.new`) & Optional Google Docs Export

* **Google Vids (`vids.new`) Assembly Notes**：Include a concise post-production checklist reminding the user to import downloaded `720p/1080p` MP4 clips into **Google Vids (`vids.new`)**, overlay the title card, top-left Traditional Chinese character name cards, `1–1.5s` reused fast-cut montage, unified royalty-free background music (ducked during dialogue), and ending poll + invite cards, then export MP4.
* **Google Docs Export (when Docs tools are available)**：If creating a Google Doc (`【議題遊戲前導片】遊戲名稱`), format each Scene as a portrait-friendly 2-column vertical card (`項目 | 內容`), highlighting the Google Flow Video Prompt row in dark blue (`#1155CC`) with blank-line separation, and run a post-creation formatting pass to verify colors and spacing.

## Gotchas

* **NEVER forget `x1`**：Google Flow defaults video output count to `x2` (double credits). Always remind the user to select `x1`.
* **NEVER mix up `Ingredients` vs `Frames`**：Only `Omni 1.2 Flash` in `Ingredients` mode supports `@Voice` for consistent Taiwan Mandarin speech; `Frames` mode is for silent/motion-locked clips (`nobody speaks`).
* **ALWAYS mute AI music & burned-in text**：Include `absolutely no background music, strictly no subtitles` in every video prompt so Google Vids can add one unified soundtrack and crisp Traditional Chinese title/character cards.
