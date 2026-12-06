# THIRD_PARTY_NOTICES：第三方工具與素材授權（純雲端 Google Flow 版）

> 本 repo **不含任何 AI 模型權重**，亦**不呼叫本機 ComfyUI**。預設所有圖片、影片與原生聲音皆由雲端 Google Flow 生成，請遵守 Google 服務條款與您的方案授權；若使用者經 `tools/hardware_check.py` 評估後選擇啟用選配的獨立版 `Ming-3.0-TTS-0.5b`（免 ComfyUI），其模型權重需由使用者自行指向本機快取或透過 `--download` 另行取得。

## 軟體與工具

| 項目 | 授權 | 用途 | 來源 |
|---|---|---|---|
| Google Flow (`flow.google.com`) | Google 服務條款／AI 方案條款 | 雲端生成圖片、影片與原生聲音 | https://flow.google.com/ |
| `chrome-devtools-mcp` | Apache-2.0 | 官方 Chrome DevTools MCP，透過 `--autoConnect` 連接本機 Chrome | https://github.com/ChromeDevTools/chrome-devtools-mcp |
| `ffmpeg` / `ffprobe` | LGPL / GPL（視發行編譯版而定） | 純本機影片轉碼、字幕燒錄、響度正規化與審查圖拼貼 | https://ffmpeg.org/ |
| `sfx/` 音效 58 個（Freesound） | CC0 1.0（每個檔的編號、網址、授權確認見 `sfx/manifest.json`） | 公有領域，可商用、免標示；本 repo 直接附檔 | https://freesound.org |
| `POUND0423/AI-drama-pound` | MIT（Copyright (c) 2026 POUND0423） | `agent/skills/shanshiba-drama/` 改寫自此，已附原授權全文 | https://github.com/POUND0423/AI-drama-pound |
| 源石黑體（選用字幕字型） | SIL Open Font License 1.1 | 本機 `assemble_flow.py` 字幕燒錄選用字型（不在 repo 內） | https://github.com/ButTaiwan/genyog-font |
| `inclusionAI/Ming-3.0-tts` & `Saganaki22/ComfyUI-Ming-3-tts` | MIT（Copyright (c) Ant Group / inclusionAI） | `tools/ming_standalone/` 免 ComfyUI 純 PyTorch 推論程式改寫自此，已附完整授權與聲明於 [LICENSE](tools/ming_standalone/LICENSE) 與 [NOTICE.md](tools/ming_standalone/NOTICE.md) | https://github.com/inclusionAI/Ming-3.0-tts 、 https://github.com/Saganaki22/ComfyUI-Ming-3-tts |
| `Comfy-Org/comfy-kitchen`（RoPE 參考公式） | Apache-2.0（Copyright (c) 2025 Comfy Org） | `tools/ming_standalone/model.py` 中純 PyTorch RoPE 算式（`apply_rope_split_half` / `apply_rope_interleaved`）沿用自該專案公式，已附全文於 [LICENSE-ComfyKitchen.txt](tools/ming_standalone/LICENSE-ComfyKitchen.txt) | https://github.com/Comfy-Org/comfy-kitchen |
| `inclusionAI/Ming-3.0-tts-0.5b`（權重／詞表／`campplus.onnx`） | MIT（固定鎖定版本 `ffd36ab5764c39c7e5565dfed66a3aeeced58ab9`） | 使用者自行加上 `--download` 時之官方權重與資產下載來源（亦相容 `drbaph/Ming-3.0-tts-ComfyUI` 權重；均未納入本 repo） | https://huggingface.co/inclusionAI/Ming-3.0-tts-0.5b 、 https://huggingface.co/drbaph/Ming-3.0-tts-ComfyUI |

## 公開發布提醒

- 公開影片於 YouTube、Facebook 等平台時，請依平台規定明確標示內容為 AI 生成（「已變更或合成的內容」）。
- 本整理僅供參考，並非法律意見；若涉及商業營利或特定授權疑慮，請依實際使用的工具與條款自行確認。
