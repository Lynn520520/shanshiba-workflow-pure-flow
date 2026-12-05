"""安全註冊官方 chrome-devtools-mcp 到 AI 用戶端設定檔。
保留既有 mcpServers 設定；預設不產生 .bak 備份（避免留存含其他金鑰之舊設定複本，需備份請加 --backup），Chrome >= 144 自動啟用 --autoConnect。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def detect_chrome_major() -> int | None:
    """偵測本機 Google Chrome 主版本號（Windows / macOS / Linux）。"""
    if os.name == "nt":
        candidates = [
            Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
        ]
        for exe in candidates:
            if exe.exists():
                ps_cmd = f"(Get-Item '{str(exe)}').VersionInfo.ProductVersion"
                res = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_cmd],
                    capture_output=True, text=True, check=False,
                )
                ver = res.stdout.strip()
                if ver and ver.split(".")[0].isdigit():
                    return int(ver.split(".")[0])
    else:
        for cmd in ("google-chrome", "chromium", "chromium-browser"):
            path = shutil.which(cmd)
            if path:
                res = subprocess.run([path, "--version"], capture_output=True, text=True, check=False)
                for tok in res.stdout.split():
                    if tok.split(".")[0].isdigit():
                        return int(tok.split(".")[0])
    return None


def find_npx() -> str:
    """取得 npx 可執行檔路徑。"""
    if os.name == "nt":
        found = shutil.which("npx.cmd") or shutil.which("npx")
        return found or r"C:\Program Files\nodejs\npx.cmd"
    return shutil.which("npx") or "npx"


def default_config_path(client: str) -> Path:
    home = Path.home()
    if client == "antigravity":
        return home / ".gemini" / "config" / "mcp_config.json"
    if client == "claude":
        return home / ".claude.json"
    raise SystemExit(f"不支援的 client: {client}")


def main() -> None:
    parser = argparse.ArgumentParser(description="安裝或更新官方 chrome-devtools-mcp 設定")
    parser.add_argument("--client", choices=("antigravity", "claude"), default="antigravity", help="目標 AI 用戶端（預設 antigravity）")
    parser.add_argument("--config", type=Path, help="自訂 MCP 設定 JSON 路徑（覆蓋 --client 預設路徑）")
    parser.add_argument("--pkg-version", default="1.15.0", help="chrome-devtools-mcp 套件版本（預設 1.15.0 已實測通過）")
    parser.add_argument("--latest", action="store_true", help="改用 @latest 而非固定版本")
    parser.add_argument("--no-auto-connect", action="store_true", help="停用 --autoConnect（預設 Chrome >= 144 自動啟用）")
    parser.add_argument("--unrestricted-paths", action="store_true", help="加上 --allow-unrestricted-paths，允許直接上傳非暫存資料夾檔案")
    parser.add_argument("--backup", action="store_true", help="寫入前備份 .bak 檔（預設不備份，避免在設定目錄留存含其他金鑰的複本）")
    parser.add_argument("--dry-run", action="store_true", help="只印出本次新增／更新的 chrome-devtools 條目，不修改也不洩漏其他 MCP 伺服器內容")
    args = parser.parse_args()

    cfg_path = (args.config or default_config_path(args.client)).expanduser().resolve()
    chrome_major = detect_chrome_major()
    npx_path = find_npx()

    pkg_spec = "chrome-devtools-mcp@latest" if args.latest else f"chrome-devtools-mcp@{args.pkg_version}"
    mcp_args = ["-y", pkg_spec]
    use_auto = (not args.no_auto_connect) and (chrome_major is None or chrome_major >= 144)
    if use_auto:
        mcp_args.append("--autoConnect")
    if args.unrestricted_paths:
        mcp_args.append("--allow-unrestricted-paths")

    existing = {}
    if cfg_path.exists():
        raw = cfg_path.read_text(encoding="utf-8").strip()
        if raw:
            existing = json.loads(raw)

    other_servers = [k for k in existing.get("mcpServers", {}).keys() if k != "chrome-devtools"]
    entry = {
        "command": npx_path,
        "args": mcp_args,
    }
    servers = existing.setdefault("mcpServers", {})
    servers["chrome-devtools"] = entry

    print(f"[detect] Chrome major={chrome_major or 'unknown'} | npx={npx_path} | pkg={pkg_spec}")
    print(f"[target] {cfg_path}")
    print(f"[preserve] 保留既有伺服器名稱（內容略過不輸出）: {', '.join(other_servers) if other_servers else '(無)'}")

    if args.dry_run:
        print("[dry-run] 本次預計新增／更新的條目（僅 chrome-devtools，不寫入且不建立備份）：")
        print(json.dumps({"mcpServers": {"chrome-devtools": entry}}, indent=2, ensure_ascii=False))
        return

    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    if cfg_path.exists() and args.backup:
        bak = cfg_path.with_suffix(cfg_path.suffix + ".bak")
        shutil.copy2(cfg_path, bak)
        print(f"[backup] 已備份原設定至 {bak}（提醒：勿將含敏感設定的備份納入版控，確認無誤後請刪除）")

    rendered = json.dumps(existing, indent=2, ensure_ascii=False) + "\n"
    cfg_path.write_text(rendered, encoding="utf-8")
    print("[ok] 已安全寫入 chrome-devtools MCP 設定。")
    print("\n接下來請手動完成最後 2 步：")
    print("  1. 在你的 AI 用戶端重新整理（Refresh）已安裝的 MCP 伺服器，確認 chrome-devtools 啟用。")
    if use_auto:
        print("  2. 建議開啟專用 Chrome 設定檔，前往：chrome://inspect/#remote-debugging")
        print("     勾選 'Allow remote debugging for this browser instance'。")


if __name__ == "__main__":
    main()
