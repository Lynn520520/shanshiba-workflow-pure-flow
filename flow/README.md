# flow/：純雲端 Google Flow 製片指南（圖片・影片・聲音全由 Flow 生成）

本資料夾用於「**100% 使用 Google Flow（`https://flow.google.com/`）生成圖片、影片與固定聲音**」的純雲端製片路線。預設採用 Google Flow **`Omni 1.2 Flash`「素材」模式＋`@語音`** 固定角色聲音與旁白；**一般教師免裝 PyTorch、免下載任何模型權重、免開 ComfyUI**。若想確認本機電腦是否足夠跑選配的獨立版 `Ming-3.0-TTS`，可選做執行 `python tools/hardware_check.py`。

---

## 1. 為什麼選官方 `chrome-devtools-mcp`，不用第三方 Flow MCP？

實測結果：
- 第三方 `google-flow-mcp`（Alpha v0.2.3）寫死舊網域 `labs.google/fx/tools/flow` 與英文 UI 標籤，在繁體中文 `flow.google.com` 會卡在帳號驗證逾時。
- **官方 `chrome-devtools-mcp@1.15.0 --autoConnect`**：數秒即可直接連上日常已登入的 Chrome（`chrome://inspect/#remote-debugging`；建議使用專用 Chrome 設定檔），免裝非官方擴充、支援繁體中文介面、能直接上傳圖片並監看網路層媒體 URL 做下載雙保險。

---

## 2. Google Flow 純雲端工作流規格與雙分鏡策略

| 項目 | 實況與建議設定 |
|---|---|
| 入口網址 | `https://flow.google.com/`（專案頁 `https://flow.google.com/project/<uuid>`） |
| 圖片生成（定妝／首尾幀／封面） | 於 Flow **`角色`**／**`圖片`** 模式生成，目前**不扣 Flow 點數（0 點）**；推薦 **`Nano Banana Pro`**（Google AI Pro 每日 100 次）搭配**暖色大光圈電影感（`85mm f/1.2`、黃金時刻窗光、35mm 底片暖調）**，或 `Nano Banana 2.1`（與 2 Lite 合併每日 1,000 張）；務必鎖定 **`x 1`**；若設定「生成前需確認＝一律」，送件時按單次核准 |
| **策略 A：人物開口講話／固定旁白（預設）** | 切至 **`Omni 1.2 Flash`「影片 → 素材」**（Ingredients），同時掛載 **`@角色`**（或背景／物件參考圖）＋ **`@語音`**（角色綁定或專案同一支固定語音），維持多鏡人聲與外觀一致（官方文件僅列 `Omni Flash` 素材模式支援 `@Voice`；`Veo 3.1 - Lite` 素材模式僅支援 8 秒且未列 `@Voice`） |
| **策略 B：精準控制畫面／轉場鏡頭（預設）** | 切至 **`影片 → 影格`**（Frames），放入圖像模式先審過的首幀 **`開始`**，或 **`開始`＋`結束`** 生成平滑轉場（此模式不可掛 `@語音`，建議用於空景、特寫反應或純環境音鏡頭；若要「精準控畫面＋固定聲音講話」請拆成兩鏡） |
| 影片模型與比例 | **`Omni 1.2 Flash`**（預設）或 **`Veo 3.1 - Lite`**（`影格`模式）；`16:9`（橫式）或 `9:16`（直式，注意目前 `assemble_flow.py` 固定輸出橫式 1080p）；數量強制鎖定 **`x 1`** |
| 手動片長與台詞建議 | 使用 `Omni 1.2 Flash` 建議於長度滑桿手動設為 **4 秒**，單鏡台詞建議 **≤ 12 字**（`check-lines` 只檢查字數） |
| 下載選項與人工聽審 | **`Omni 1.2 Flash`（Plus / Pro / Ultra 方案）可選 `1080p 已提升畫質`**（免費方案最高 720p；`4K` 須 Ultra）；**`Veo 3.1 - Lite` 為原生 `720p` 下載**；皆須逐鏡串行下載。`flow_stage.py collect` 會驗證視訊並回報 `audio_streams` 音軌數（零音軌一樣會歸檔），有聲鏡仍須人工確認音軌數與聽審音訊 |
| 本機 ComfyUI／Ming-3.0-TTS／cosy_vc | **預設不使用／ComfyUI 已暫停** | 一般教師電腦免 3D 顯卡直接走 Flow `@Voice`；若想評估這台電腦能否跑選配的免 ComfyUI 獨立版 `Ming-3.0-TTS-0.5b`（建議 `≥ 4–6 GiB` VRAM）或 `cosy_vc` 換聲（建議 `≥ 2–4 GiB` VRAM），可執行 `python tools/hardware_check.py`（或雙擊 `tools/check_hardware.cmd`）自動偵測並由使用者決定是否啟用 |
| Windows 字幕合成注意 | `ffmpeg 9.0.1` `drawtext` 若傳入含中文或非 ASCII 的絕對路徑容易存取違規（`0xC0000005`），`assemble_flow.py` 已自動將字型複製到暫存目錄並切換 `cwd` 以純 ASCII 相對檔名呼叫（目前統一輸出橫式 `1920x1080`） |

---

## 3. 四大實測避坑與 `flow_stage.py` 用法

1. **分清「素材模式」與「影格模式」及拆鏡規則**：
   - 需要角色開口說話或固定畫外旁白 → **切 `Omni 1.2 Flash`「素材」模式**，點 `+` 同時加掛 `@角色`（或場景參考圖）與 `@語音`（`語音` 分頁或角色綁定音色）。
   - 需要精準鎖死開頭／結尾構圖或兩張圖之間轉場 → **切「影格」模式**，把首尾幀拖進 **`開始`**／**`結束`** 框（此模式不可附加 `@語音`，硬送會報錯；若同時要精準首尾幀與固定聲音對白，請拆成一鏡影格控畫面＋一鏡素材講台詞）。
2. **上傳本地圖片先經 `$env:TEMP` 中轉**：
   `chrome-devtools-mcp` 未加 `--allow-unrestricted-paths` 時，只允許上傳系統暫存目錄或設定好的 workspace roots 內檔案。
   ```powershell
   python flow/flow_stage.py stage path\to\first_frame.png
   # 印出暫存路徑後交給 chrome-devtools upload_file；整輪完成後清理：
   python flow/flow_stage.py clean
   ```
   > **多素材專案選圖防呆**：若專案媒體庫裡已有舊圖片，新圖上傳至 100% 後右側預覽可能仍選中舊圖。務必先在素材清單點擊新上傳（或剛生成）的檔名確認焦點切換，再點「新增至提示詞」。
3. **展開選單會擋點擊（Angular CDK Overlay）**：
   在 Flow 展開設定或下拉選單後，若要點選選單外的按鈕，先呼叫 `press_key`（`Escape`）或點面板關閉鈕。
4. **4 秒短鏡台詞建議 ≤ 12 字＋下載歸檔與純 `ffmpeg` 組裝**：
   ```powershell
   python flow/flow_stage.py check-lines pipeline/template_flow/shots_example.json

   # 先就地用 ffprobe 驗證視訊並原子防覆寫搬移（--file 與具體檔案路徑 --out 皆為必填；加 --force 才允許替換既有檔；collect 會回報 audio_streams 數，零音軌一樣會歸檔，有聲鏡仍須人工核對音軌數與聽審）
   python flow/flow_stage.py collect --file "$env:USERPROFILE\Downloads\clip.mp4" --out work/S01/flow_raw.mp4

   # 所有鏡頭收集完畢後，以純 ffmpeg 統一規格、響度正規化（-16 LUFS）並燒錄字幕：
   python pipeline/template_flow/assemble_flow.py pipeline/template_flow/shots_example.json --work-dir work --out-dir cut
   ```

## 4. 安全與風控規範

- **建議使用專用 Chrome 設定檔**：遠端偵錯會暴露目前瀏覽器工作階段，建議另開製片專用設定檔，勿與重要個資／金融分頁混用。
- **循序送件、不併發轟炸**：一次送 1 張圖或 1 鏡影片、確認產出完成再送下一個，避免觸發 reCAPTCHA / `PUBLIC_ERROR_UNUSUAL_ACTIVITY` 暫時鎖定。
- **保留「生成前需確認＝一律」**：由使用者授權後才點擊核准扣點。
- **遇驗證碼交給人**：如頁面跳出 reCAPTCHA 或登入驗證，**立即停手請使用者親自完成**，嚴禁自動嘗試繞過。
