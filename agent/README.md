# agent：讓 AI agent 接手製作（純雲端 Google Flow 版）

| 檔案 | 用途 |
|---|---|
| `CLAUDE.md範本.md` | 專案入口範本，改名 `CLAUDE.md` 放專案根目錄 |
| `skills/flow-video/` | **核心技能**：使用官方 `chrome-devtools` MCP 操作 `https://flow.google.com/` 生成圖片（定妝／首幀／封面）、影片與原生聲音（對白／旁白／音效），並以純 `ffmpeg` 組裝成片（已暫停本機 ComfyUI） |
| `skills/shanshiba-drama/` | 編劇技能：九階段＋階段關卡、主題錨點、劇本與鏡表格式、生成前讀本試映（`tools/assemble_read.py`）、抓馬模式、審稿清單（改寫自 AI-drama-pound，MIT） |
| `skills/upload-pack/` | 上架包技能：封面三張（由 Google Flow 生成）、標題十個、說明欄、SEO 關鍵字、字幕、社群貼文、上傳設定寫進 `<片>/youtube/metadata.md`；附自查腳本 `scripts/check_pack.py` |
| `skills/codex-review/` | 叫 Codex CLI 當外部審核副手：審計畫、程式與工具、劇本、成片、要公開推送的內容（`tools/codex_review.cmd`） |

技能放到 Antigravity 的 `~/.gemini/config/skills/` 或專案的 `.claude/skills/` 底下即可載入。

協作方法（知識庫分層、記憶、工作習慣）見 [docs/05_agent協作與知識庫.md](../docs/05_agent協作與知識庫.md)。
