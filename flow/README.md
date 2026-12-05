# flow/：純雲端 Google Flow 製片指南（圖片・影片・聲音全由 Flow 生成）

本資料夾用於「**100% 使用 Google Flow（`https://flow.google.com/`）生成圖片、影片與原生聲音，並暫停所有本機 ComfyUI 與本機配音工具**」的純雲端製片路線。

---

## 1. 為什麼選官方 `chrome-devtools-mcp`，不用第三方 Flow MCP？

實測結果：
- 第三方 `google-flow-mcp`（Alpha v0.2.3）寫死舊網域 `labs.google/fx/tools/flow` 與英文 UI 標籤，在繁體中文 `flow.google.com` 會卡在帳號驗證逾時。
- **官方 `chrome-devtools-mcp@1.15.0 --autoConnect`**：數秒即可直接連上日常已登入的 Chrome（`chrome://inspect/#remote-debugging`；建議使用專用 Chrome 設定檔），免裝非官方擴充、支援繁體中文介面、能直接上傳圖片並監看網路層媒體 URL 做下載雙保險。

---

## 2. Google Flow 純雲端工作流規格

| 項目 | 實況與建議設定 |
|---|---|
| 入口網址 | `https://flow.google.com/`（專案頁 `https://flow.google.com/project/<uuid>`） |
| 圖片生成（定妝／首幀／封面） | 於 Flow 切換至**圖像模式**，鎖定 **`x 1`** 避免預設 `x 2` 多扣點數；同一專案媒體庫內的圖片可直接作為後續首幀或參考圖 |
| 影片與聲音模型 | **`Omni 1.2 Flash`**（預設）或 **`Veo 3.1 - Lite`**；對白、鏡頭外旁白與環境音皆在提示詞中指定，由 Flow 原生生成 |
| 比例與數量 | `16:9`（橫式）或 `9:16`（直式）；影片與圖像皆強制鎖定 **`x 1`** |
| 預設片長與台詞長度 | `Omni 1.2 Flash` 未另延展時預設輸出 **4 秒**（約 3.92 秒，24fps H.264 + AAC 48kHz 立體聲）；台詞建議 **≤ 12 字** |
| 下載選項 | 建議選 **`1080p 已提升畫質`**（`4K` 須 Ultra 方案）；「請勿同時進行多項畫質提升」，務必逐鏡串行下載 |
| 本機 ComfyUI／配音工具 | **本版本已全面暫停**（不啟動 ComfyUI，不執行 `Ming-3.0-TTS`、`cosy_vc` 等本機生成） |
| Windows 字幕合成注意 | `ffmpeg 9.0.1` `drawtext` 若傳入含中文或非 ASCII 的絕對路徑容易存取違規（`0xC0000005`），`assemble_flow.py` 已自動將字型複製到暫存目錄並切換 `cwd` 以純 ASCII 相對檔名呼叫 |

---

## 3. 四大實測避坑與 `flow_stage.py` 用法

1. **上傳本地圖片先經 `$env:TEMP` 中轉**：
   `chrome-devtools-mcp` 未加 `--allow-unrestricted-paths` 時，只允許上傳系統暫存目錄或設定好的 workspace roots 內檔案。
   ```powershell
   python flow/flow_stage.py stage path\to\first_frame.png
   # 印出暫存路徑後交給 chrome-devtools upload_file；整輪完成後清理：
   python flow/flow_stage.py clean
   ```
   > **多素材專案選圖防呆**：若專案媒體庫裡已有舊圖片，新圖上傳至 100% 後右側預覽可能仍選中舊圖。務必先在素材清單點擊新上傳（或剛生成）的檔名確認焦點切換，再點「新增至提示詞」。
2. **展開選單會擋點擊（Angular CDK Overlay）**：
   在 Flow 展開設定或下拉選單後，若要點選選單外的按鈕，先呼叫 `press_key`（`Escape`）或點面板關閉鈕。
3. **4 秒鏡台詞字數上限 10–12 字**：
   台詞太長會在第 4 秒直接被切掉。開拍前跑：
   ```powershell
   python flow/flow_stage.py check-lines pipeline/template_flow/shots_example.json
   ```
4. **下載歸檔與純 `ffmpeg` 成片組裝**：
   ```powershell
   # 先就地用 ffprobe 驗證再以原子防覆寫方式搬移（--file 與具體檔案路徑 --out 皆為必填；加 --force 才允許替換既有檔）
   python flow/flow_stage.py collect --file "$env:USERPROFILE\Downloads\clip.mp4" --out work/S01/flow_raw.mp4

   # 所有鏡頭收集完畢後，以純 ffmpeg 統一規格、響度正規化（-16 LUFS）並燒錄字幕：
   python pipeline/template_flow/assemble_flow.py pipeline/template_flow/shots_example.json --work-dir work --out-dir cut
   ```

## 4. 安全與風控規範

- **建議使用專用 Chrome 設定檔**：遠端偵錯會暴露目前瀏覽器工作階段，建議另開製片專用設定檔，勿與重要個資／金融分頁混用。
- **循序送件、不併發轟炸**：一次送 1 張圖或 1 鏡影片、確認產出完成再送下一個，避免觸發 reCAPTCHA / `PUBLIC_ERROR_UNUSUAL_ACTIVITY` 暫時鎖定。
- **保留「生成前需確認＝一律」**：由使用者授權後才點擊核准扣點。
- **遇驗證碼交給人**：如頁面跳出 reCAPTCHA 或登入驗證，**立即停手請使用者親自完成**，嚴禁自動嘗試繞過。
