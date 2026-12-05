# 05 AI agent 協作與知識庫（純雲端 Google Flow 版）

讓不同對話或不同 AI agent 接手時，都能立刻接上既有規則與角色外觀。

## 入口檔：`CLAUDE.md`

- 放在每個影片專案根目錄，agent 每次開工必讀。
- 範本：[agent/CLAUDE.md範本.md](../agent/CLAUDE.md範本.md)。
- 最新決策與退件修正寫在最上面，避免後續 agent 重犯同樣錯誤。

## 技能（Skills）

- `agent/skills/flow-video/`：Google Flow 純雲端拍片 SOP（圖像模式生圖、影片模式生片＋原生聲音、逐鏡歸檔與 `assemble_flow.py`）。
- `agent/skills/shanshiba-drama/`：短劇編劇、4 秒鏡台詞上限檢查與文字讀本試映。
- `agent/skills/upload-pack/`：Google Flow 封面生成、YouTube 標題／說明欄／SEO／自查腳本。
- `agent/skills/codex-review/`：外部審核副手流程（`tools/codex_review.cmd`）。

## 工作習慣

- 送件給 Google Flow 扣點前，**先報預估點數並取得使用者明確授權**。
- 一鏡一鏡循序生成與下載，絕不並發轟炸。
- 遇 reCAPTCHA 或登入驗證，立即停手交由使用者親自完成。
- 退件一次就補進專案規則，讓下一支片自動避開。
