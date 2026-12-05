# template_flow：純雲端 Google Flow 版分鏡範例

這裡放了一份 3 鏡示範分鏡 `shots_example.json` 與純 `ffmpeg` 成片組裝腳本 `assemble_flow.py`。
本版圖片（`first_frame_prompt`）、影片與聲音（`audio_mode: "flow_native"`，含露嘴對白與鏡頭外旁白）**全部由 Google Flow 雲端生成**，不依賴本機 ComfyUI 或本機配音模型。

## 快速檢查與組裝

```powershell
# 1. 檢查台詞字數是否超出 4 秒鏡建議（建議 <= 12 字）
python flow/flow_stage.py check-lines pipeline/template_flow/shots_example.json

# 2. 若首幀圖在本機（而非 Flow 專案媒體庫內），先中轉再交給 Agent 上傳至 Flow
python flow/flow_stage.py stage path\to\S01.png

# 3. 明確指定從 Downloads 下載的 MP4，先驗證再原子搬移歸檔
python flow/flow_stage.py collect --file "$env:USERPROFILE\Downloads\<下載檔名>.mp4" --out work/S01/flow_raw.mp4

# 4. 所有鏡頭歸檔為 work/<shot_id>/flow_raw.mp4 後，組裝 1080p 成片（燒字幕、-16 LUFS）、手機版與 1fps 審查總表
python pipeline/template_flow/assemble_flow.py pipeline/template_flow/shots_example.json --work-dir work --out-dir cut
```
