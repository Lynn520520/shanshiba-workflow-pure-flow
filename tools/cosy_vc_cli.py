# Copyright (c) 2026 shanshiba-workflow-pure-flow contributors. Licensed under the MIT License (see LICENSE).
# Integrates dynamically at runtime with upstream mtkresearch/BreezyVoice & Alibaba CosyVoice (Apache-2.0; see THIRD_PARTY_NOTICES.md).
"""免 ComfyUI 獨立版 BreezyVoice / CosyVoice 換聲（Voice Conversion）工具。

保留來源人聲每個字的時間軸、語氣與停頓（不經過文字辨識或重新朗讀），僅將音色
替換為目標角色參考音色；輸出 22050 Hz 單聲道 WAV。
預設不自動啟用；一般教師建議直接使用 Google Flow 素材模式 + @語音，
本工具僅供具獨立顯卡或已建置 BreezyVoice 環境的使用者選配使用。

用法範例：
  # 1. 先確認硬體與 BreezyVoice 環境是否就緒
  python tools/cosy_vc_cli.py --hardware-check

  # 2. 單句換聲（支援 WAV / FLAC / OGG 等 soundfile 格式）
  python tools/cosy_vc_cli.py --src raw_voice.wav --ref char_ref.wav --out vc_out.wav

  # 3. 批次清單換聲（預設原子防覆寫既有檔案，加 --force 才允許覆寫）
  python tools/cosy_vc_cli.py --jobs vc_jobs.json
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import ctypes
import importlib.util
import json
import logging
import os
import stat
import struct
import sys
import time
import types
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

DEFAULT_MAX_SEC = 30
DEFAULT_REF_SEC = 12


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def _install_tn_stub_if_missing() -> None:
    """Provide an in-memory pass-through tn stub on Windows where WeTextProcessing/pynini is unavailable."""
    if importlib.util.find_spec("tn") is not None:
        return

    class _PassThroughNormalizer:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def normalize(self, text: str) -> str:
            return text

    tn_mod = types.ModuleType("tn")
    for sub in ("chinese", "english"):
        sub_pkg = types.ModuleType(f"tn.{sub}")
        norm_mod = types.ModuleType(f"tn.{sub}.normalizer")
        norm_mod.Normalizer = _PassThroughNormalizer  # type: ignore[attr-defined]
        sub_pkg.normalizer = norm_mod  # type: ignore[attr-defined]
        setattr(tn_mod, sub, sub_pkg)
        sys.modules[f"tn.{sub}"] = sub_pkg
        sys.modules[f"tn.{sub}.normalizer"] = norm_mod
    sys.modules["tn"] = tn_mod


def _parse_int_range(value: Any, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, (bool, float)):
        raise SystemExit(f"[error] {name} 必須為整數，不可為布林或小數（收到 {value!r}）。")
    if isinstance(value, str) and not value.strip().lstrip("+-").isdigit():
        raise SystemExit(f"[error] {name} 必須為整數（收到 {value!r}）。")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise SystemExit(f"[error] {name} 必須為整數，收到 {value!r}。") from exc
    if not (minimum <= parsed <= maximum):
        raise SystemExit(f"[error] {name}={parsed} 超出範圍 [{minimum}, {maximum}]。")
    return parsed


def _same_path(a: Path, b: Path) -> bool:
    try:
        if a.exists() and b.exists():
            return os.path.samefile(a, b)
    except OSError:
        pass
    # Lexical fallback only — callers already validated both paths without following symlinks on outputs.
    if os.name == "nt":
        return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))
    return str(a) == str(b)


def _file_identity(p: Path) -> Optional[Tuple[int, int]]:
    try:
        st = p.stat()
        return (st.st_dev, st.st_ino)
    except OSError:
        return None


def _load_jobs(args: argparse.Namespace) -> Tuple[List[Dict[str, Path]], List[Path], set[Tuple[int, int]]]:
    base_dir = Path.cwd()
    jobs_file: Optional[Path] = None
    if args.jobs:
        jobs_file = Path(args.jobs).expanduser().resolve()
        if not jobs_file.is_file():
            raise SystemExit(f"[error] 找不到批次清單檔: {jobs_file}")
        try:
            raw = json.loads(jobs_file.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SystemExit(f"[error] 無法讀取或解析 --jobs JSON: {exc}") from exc
        if not isinstance(raw, list) or not raw:
            raise SystemExit("[error] --jobs JSON 必須是非空陣列。")
        base_dir = jobs_file.parent
        raw_jobs = raw
    else:
        if not args.src or not args.ref or not args.out:
            raise SystemExit(
                "[error] 單句換聲必須同時提供 --src <來源音訊>、--ref <目標音色> 與 --out <輸出.wav>，或改用 --jobs <清單.json>。"
            )
        raw_jobs = [{"src": args.src, "ref": args.ref, "out": args.out}]

    normalized: List[Dict[str, Path]] = []
    protected_inputs: List[Path] = [jobs_file] if jobs_file is not None else []
    for idx, job in enumerate(raw_jobs, 1):
        if not isinstance(job, dict):
            raise SystemExit(f"[error] 第 {idx} 筆工作必須為 JSON 物件（dict）。")
        resolved: Dict[str, Path] = {}
        for key in ("src", "ref", "out"):
            val = job.get(key)
            if not isinstance(val, str) or not val.strip():
                raise SystemExit(f"[error] 第 {idx} 筆工作的 {key!r} 必須為非空路徑字串。")
            p = Path(val).expanduser()
            if not p.is_absolute():
                p = base_dir / p
            if key == "out":
                lex_out = _safe_lexical_output_path(p)
                resolved[key] = lex_out
            else:
                resolved[key] = p.resolve()

        for in_key in ("src", "ref"):
            if not resolved[in_key].is_file():
                raise SystemExit(f"[error] 第 {idx} 筆找不到 {in_key} 檔案: {resolved[in_key]}")
            protected_inputs.append(resolved[in_key])

        if any(_same_path(resolved["out"], prev["out"]) for prev in normalized):
            raise SystemExit(f"[error] 批次清單內有重複或別名衝突的輸出路徑: {resolved['out']}")
        if resolved["out"].exists() and not args.force:
            raise SystemExit(
                f"[error] 輸出檔已存在，為避免誤覆寫已停止：{resolved['out']}（若確定要覆寫請加 --force）"
            )
        normalized.append(resolved)

    protected_ids = {ident for p in protected_inputs if (ident := _file_identity(p)) is not None}
    for idx, item in enumerate(normalized, 1):
        if any(_same_path(item["out"], inp) for inp in protected_inputs):
            raise SystemExit(
                f"[error] 第 {idx} 筆的輸出路徑與本批輸入音檔或清單重疊（即使加 --force 亦禁止覆寫輸入檔）：{item['out']}"
            )
    return normalized, protected_inputs, protected_ids


def _load_mono_16k(path: Path, max_seconds: int):
    import soundfile as sf
    import torch
    import torchaudio.functional as AF

    info = sf.info(str(path))
    if info.frames <= 0 or info.samplerate <= 0:
        raise ValueError(f"音檔內容為空或格式無效: {path}")
    read_frames = min(int(info.frames), int(info.samplerate) * max_seconds)
    data, sr = sf.read(str(path), frames=read_frames, dtype="float32", always_2d=True)
    if data.shape[0] == 0:
        raise ValueError(f"音檔內容為空（0 samples）: {path}")
    wave = torch.from_numpy(data.T.copy()).float().cpu()
    if wave.shape[0] > 1:
        wave = wave.mean(dim=0, keepdim=True)
    if int(sr) != 16000:
        wave = AF.resample(wave, int(sr), 16000)
    return wave[:, : 16000 * max_seconds]


def _is_reparse_or_symlink(path: Path) -> bool:
    if path.is_symlink():
        return True
    if os.name == "nt":
        try:
            st = os.lstat(path)
            reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
            return bool(getattr(st, "st_file_attributes", 0) & reparse_flag)
        except OSError:
            return False
    return False


def _assert_no_symlink_chain(path: Path) -> None:
    cur = path
    while True:
        if _is_reparse_or_symlink(cur):
            raise RuntimeError(f"安全防護拒絕經過或寫入符號連結／聯接點：{cur}")
        parent = cur.parent
        if parent == cur:
            break
        cur = parent


def _safe_lexical_output_path(raw_path: Path) -> Path:
    """Validate output path lexically without permitting '..' traversal across unpinned segments."""
    p = Path(raw_path).expanduser()
    if ".." in p.parts:
        raise RuntimeError(f"安全防護不允許輸出路徑包含 '..'，請改指定明確路徑：{raw_path}")
    if not p.is_absolute():
        cwd_clean = _safe_lexical_output_path(Path.cwd())
        p = cwd_clean / p
    parts = p.parts
    if not parts:
        raise RuntimeError(f"無效的輸出路徑：{raw_path}")
    anchor = Path(parts[0])
    if _is_reparse_or_symlink(anchor):
        raise RuntimeError(f"安全防護拒絕經過或寫入符號連結／聯接點：{anchor}")
    cur = anchor
    for seg in parts[1:]:
        if seg in ("", "."):
            continue
        cur = cur / seg
        if _is_reparse_or_symlink(cur):
            raise RuntimeError(f"安全防護拒絕經過或寫入符號連結／聯接點：{cur}")
    _assert_no_symlink_chain(cur)
    return cur


def _guard_output_target(
    raw_out: Path,
    protected_inputs: Sequence[Path],
    protected_ids: set[Tuple[int, int]],
) -> Path:
    lex = _safe_lexical_output_path(raw_out)
    target_id = _file_identity(lex)
    if (target_id is not None and target_id in protected_ids) or any(
        _same_path(lex, inp) for inp in protected_inputs
    ):
        raise RuntimeError(f"安全防護拒絕覆寫本批輸入或清單檔案：{lex}")
    return lex


@contextmanager
def _open_pinned_posix_dir_fd(target_dir: Path, *, create_missing: bool = False) -> Iterator[int]:
    """Walk every segment from anchor with O_DIRECTORY|O_NOFOLLOW (creating missing subdirs while pinned)."""
    parts = target_dir.parts
    if not parts:
        raise RuntimeError(f"無效的目標目錄: {target_dir}")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    cur_fd = os.open(parts[0], flags)
    try:
        for seg in parts[1:]:
            try:
                nxt_fd = os.open(seg, flags, dir_fd=cur_fd)
            except FileNotFoundError:
                if not create_missing:
                    raise
                try:
                    os.mkdir(seg, mode=0o755, dir_fd=cur_fd)
                except FileExistsError:
                    pass
                nxt_fd = os.open(seg, flags, dir_fd=cur_fd)
            os.close(cur_fd)
            cur_fd = nxt_fd
        yield cur_fd
    finally:
        os.close(cur_fd)


def _posix_exchange_in_dir(src_dir_fd: int, name_a: str, dst_dir_fd: int, name_b: str) -> None:
    """Atomically exchange two entries across dir fds (Linux renameat2 / macOS renameatx_np)."""
    a_bytes = os.fsencode(name_a)
    b_bytes = os.fsencode(name_b)
    if sys.platform.startswith("linux"):
        libc = ctypes.CDLL(None, use_errno=True)
        fn = getattr(libc, "renameat2", None)
        if fn is None:
            raise NotImplementedError("libc lacks renameat2")
        fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        fn.restype = ctypes.c_int
        rc = fn(src_dir_fd, a_bytes, dst_dir_fd, b_bytes, 2)  # RENAME_EXCHANGE = 2
        if rc != 0:
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err), name_b)
        return
    if sys.platform == "darwin":
        libc = ctypes.CDLL("libSystem.B.dylib", use_errno=True)
        fn = getattr(libc, "renameatx_np", None)
        if fn is None:
            raise NotImplementedError("libSystem lacks renameatx_np")
        fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        fn.restype = ctypes.c_int
        rc = fn(src_dir_fd, a_bytes, dst_dir_fd, b_bytes, 2)  # RENAME_SWAP = 2
        if rc != 0:
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err), name_b)
        return
    raise NotImplementedError(f"Atomic directory exchange not supported on {sys.platform}")


@contextmanager
def _posix_private_staging_dir(parent_fd: int) -> Iterator[Tuple[int, str, Dict[str, Any]]]:
    """Create and pin a private 0700 staging directory inside a trusted parent_fd (POSIX)."""
    import secrets

    dir_st = os.fstat(parent_fd)
    geteuid = getattr(os, "geteuid", None)
    euid = geteuid() if geteuid is not None else None
    sticky = getattr(stat, "S_ISVTX", 0o1000)
    if euid is not None and dir_st.st_uid != euid and not (dir_st.st_mode & sticky):
        raise RuntimeError("安全防護拒絕於非本人擁有且未設 sticky bit 的目錄建立暫存目錄")

    stage_name = f".vc_stage_{secrets.token_hex(6)}"
    os.mkdir(stage_name, mode=0o700, dir_fd=parent_fd)
    stage_fd = -1
    stage_dir_id: Optional[Tuple[int, int]] = None
    stage_verified = False
    state: Dict[str, Any] = {"unlink_id": None, "preserve_backup": False}
    try:
        stage_fd = os.open(stage_name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        st = os.fstat(stage_fd)
        if not stat.S_ISDIR(st.st_mode) or (euid is not None and st.st_uid != euid):
            raise RuntimeError("安全防護拒絕非本人擁有的暫存目錄")
        if (st.st_mode & 0o077) != 0:
            os.fchmod(stage_fd, 0o700)
        stage_dir_id = (st.st_dev, st.st_ino)
        stage_verified = True
        yield stage_fd, stage_name, state
    finally:
        # Never unlink or rmdir anything if staging directory verification failed or backup must be preserved.
        if stage_verified and not state["preserve_backup"] and stage_fd >= 0 and state["unlink_id"] is not None:
            try:
                cur_st = os.stat("output.wav", dir_fd=stage_fd, follow_symlinks=False)
                if (cur_st.st_dev, cur_st.st_ino) == state["unlink_id"]:
                    os.unlink("output.wav", dir_fd=stage_fd)
            except OSError:
                pass
        can_rmdir = False
        if stage_verified and not state["preserve_backup"] and stage_dir_id is not None:
            try:
                p_st = os.stat(stage_name, dir_fd=parent_fd, follow_symlinks=False)
                can_rmdir = (p_st.st_dev, p_st.st_ino) == stage_dir_id
            except OSError:
                can_rmdir = False
        if stage_fd >= 0:
            os.close(stage_fd)
        if can_rmdir:
            try:
                os.rmdir(stage_name, dir_fd=parent_fd)
            except OSError:
                pass


def _posix_stat_reg(dir_fd: int, name: str) -> os.stat_result:
    """Stat name without following symlinks or opening FIFOs/device nodes; require regular file."""
    st = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
    if not stat.S_ISREG(st.st_mode):
        raise RuntimeError(f"安全防護拒絕非一般檔案（可能為符號連結、FIFO、裝置檔或目錄）：{name}")
    return st


def _win_setup_native_api():
    from ctypes import wintypes

    class _UnicodeString(ctypes.Structure):
        _fields_ = [
            ("Length", wintypes.USHORT),
            ("MaximumLength", wintypes.USHORT),
            ("Buffer", wintypes.LPWSTR),
        ]

    class _ObjectAttributes(ctypes.Structure):
        _fields_ = [
            ("Length", wintypes.ULONG),
            ("RootDirectory", wintypes.HANDLE),
            ("ObjectName", ctypes.POINTER(_UnicodeString)),
            ("Attributes", wintypes.ULONG),
            ("SecurityDescriptor", ctypes.c_void_p),
            ("SecurityQualityOfService", ctypes.c_void_p),
        ]

    class _IoStatusBlock(ctypes.Structure):
        _fields_ = [("Status", ctypes.c_long), ("Information", ctypes.c_size_t)]

    class _ByHandleFileInfo(ctypes.Structure):
        _fields_ = [
            ("dwFileAttributes", wintypes.DWORD),
            ("ftCreationTime", wintypes.FILETIME),
            ("ftLastAccessTime", wintypes.FILETIME),
            ("ftLastWriteTime", wintypes.FILETIME),
            ("dwVolumeSerialNumber", wintypes.DWORD),
            ("nFileSizeHigh", wintypes.DWORD),
            ("nFileSizeLow", wintypes.DWORD),
            ("nNumberOfLinks", wintypes.DWORD),
            ("nFileIndexHigh", wintypes.DWORD),
            ("nFileIndexLow", wintypes.DWORD),
        ]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.DuplicateHandle.argtypes = [
        wintypes.HANDLE,
        wintypes.HANDLE,
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.HANDLE),
        wintypes.DWORD,
        wintypes.BOOL,
        wintypes.DWORD,
    ]
    k32.DuplicateHandle.restype = wintypes.BOOL
    k32.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ByHandleFileInfo)]
    k32.GetFileInformationByHandle.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL

    return k32, ntdll, wintypes, _UnicodeString, _ObjectAttributes, _IoStatusBlock, _ByHandleFileInfo


def _win_make_ustr(us_cls, text: str):
    from ctypes import wintypes

    raw_bytes = text.encode("utf-16-le")
    # Reserve +2 bytes for terminating UTF-16 NUL inside USHORT MaximumLength (<= 0xFFFE).
    if len(raw_bytes) > 0xFFFC:
        raise RuntimeError(f"檔名過長（超過 UTF-16 限制）：{text}")
    buf = ctypes.create_unicode_buffer(text)
    us = us_cls(len(raw_bytes), len(raw_bytes) + 2, ctypes.cast(buf, wintypes.LPWSTR))
    return us, buf


def _win_query_handle_attrs(k32, info_cls, h: int, label: Any) -> int:
    info = info_cls()
    if not k32.GetFileInformationByHandle(h, ctypes.byref(info)):
        raise RuntimeError(f"無法查詢目標控制代碼屬性：{label}")
    return int(info.dwFileAttributes)


def _win_handle_file_id(h: int, k32, wintypes) -> Tuple[int, int]:
    import msvcrt

    proc = k32.GetCurrentProcess()
    h_dup = wintypes.HANDLE()
    if not k32.DuplicateHandle(proc, h, proc, ctypes.byref(h_dup), 0, False, 2):
        raise OSError(ctypes.get_last_error(), "DuplicateHandle failed")
    fd = -1
    try:
        fd = msvcrt.open_osfhandle(h_dup.value, os.O_RDONLY)
        st = os.fstat(fd)
        return (st.st_dev, st.st_ino)
    finally:
        if fd >= 0:
            os.close(fd)
        elif h_dup.value:
            k32.CloseHandle(h_dup.value)


def _win_rename_handle_relative(ntdll, io_cls, h_file: int, root_dir: int, new_name: str, *, replace: bool) -> int:
    name_bytes = new_name.encode("utf-16-le")
    if ctypes.sizeof(ctypes.c_void_p) == 8:
        header = struct.pack("<B7xQI", 1 if replace else 0, int(root_dir), len(name_bytes))
    else:
        header = struct.pack("<B3xII", 1 if replace else 0, int(root_dir), len(name_bytes))
    buf = ctypes.create_string_buffer(header + name_bytes)
    iosb = io_cls()
    st = ntdll.NtSetInformationFile(h_file, ctypes.byref(iosb), buf, len(header) + len(name_bytes), 10)
    return int(st) & 0xFFFFFFFF


def _win_delete_by_handle(ntdll, io_cls, h_file: int) -> int:
    iosb = io_cls()
    disp = ctypes.create_string_buffer(b"\x01")
    st = ntdll.NtSetInformationFile(h_file, ctypes.byref(iosb), disp, 1, 13)
    return int(st) & 0xFFFFFFFF


def _win_ntstatus_reason(st: int) -> str:
    reasons = {
        0xC0000022: "存取權限不足 (STATUS_ACCESS_DENIED)",
        0xC0000034: "找不到目標檔案 (STATUS_OBJECT_NAME_NOT_FOUND)",
        0xC0000035: "目標檔名已存在或被外部占用 (STATUS_OBJECT_NAME_COLLISION)",
        0xC0000043: "檔案正在被其他程序使用中 (STATUS_SHARING_VIOLATION)",
    }
    desc = reasons.get(st)
    return f"{desc} [0x{st:08x}]" if desc else f"NTSTATUS 0x{st:08x}"


@contextmanager
def _pin_windows_dir_handles(parent: Path, *, create_missing: bool = False) -> Iterator[Tuple[Any, ...]]:
    """Open and lock every directory segment via handle-relative NtCreateFile (zero string-path traversal)."""
    (
        k32,
        ntdll,
        wintypes,
        us_cls,
        oa_cls,
        io_cls,
        info_cls,
    ) = _win_setup_native_api()
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    dir_flag = getattr(stat, "FILE_ATTRIBUTE_DIRECTORY", 0x0010)
    invalid = wintypes.HANDLE(-1).value

    parts = parent.parts
    if not parts:
        raise RuntimeError(f"無效的目標目錄：{parent}")

    def _assert_all_pinned(handles: Sequence[int], paths: Sequence[Path]) -> None:
        for h_chk, p_chk in zip(handles, paths):
            attrs = _win_query_handle_attrs(k32, info_cls, h_chk, p_chk)
            if attrs & reparse_flag:
                raise RuntimeError(f"安全防護拒絕通過 NTFS 符號連結／聯接點目錄：{p_chk}")
            if not (attrs & dir_flag):
                raise RuntimeError(f"目標上層路徑並非目錄：{p_chk}")

    handles: List[int] = []
    tracked_paths: List[Path] = []
    cur = Path(parts[0])
    # FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES | SYNCHRONIZE = 0x00100081
    # Root handle uses FILE_SHARE_READ|WRITE on leaf, FILE_SHARE_READ only on strict ancestors (no DELETE share).
    root_share = 3 if len(parts) == 1 else 1
    try:
        h0 = k32.CreateFileW(str(cur), 0x00100081, root_share, None, 3, 0x02200000, None)
        if not h0 or h0 == invalid:
            raise RuntimeError(f"無法鎖定磁碟根目錄控制碼（Win32 error {ctypes.get_last_error()}）：{cur}")
        handles.append(h0)
        tracked_paths.append(cur)
        _assert_all_pinned(handles, tracked_paths)

        for idx, seg in enumerate(parts[1:], 1):
            is_leaf = idx == len(parts) - 1
            cur = cur / seg
            us, _buf = _win_make_ustr(us_cls, seg)
            oa = oa_cls(ctypes.sizeof(oa_cls), handles[-1], ctypes.pointer(us), 0x40, None, None)
            iosb = io_cls()
            h_nxt = wintypes.HANDLE()
            # FILE_OPEN_IF = 3, FILE_OPEN = 1; FILE_DIRECTORY_FILE | FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT = 0x00200021
            disp = 3 if create_missing else 1
            share = 3 if is_leaf else 1
            st = int(
                ntdll.NtCreateFile(
                    ctypes.byref(h_nxt),
                    0x00100081,
                    ctypes.byref(oa),
                    ctypes.byref(iosb),
                    None,
                    0x10,
                    share,
                    disp,
                    0x00200021,
                    None,
                    0,
                )
            ) & 0xFFFFFFFF
            if st != 0 or not h_nxt.value or h_nxt.value == invalid:
                raise RuntimeError(f"無法鎖定輸出目錄控制碼（NTSTATUS 0x{st:08x}）：{cur}")
            handles.append(h_nxt.value)
            tracked_paths.append(cur)
            _assert_all_pinned(handles, tracked_paths)

        yield (
            k32,
            ntdll,
            wintypes,
            us_cls,
            oa_cls,
            io_cls,
            info_cls,
            handles,
            tracked_paths,
            lambda: _assert_all_pinned(handles, tracked_paths),
        )
    finally:
        for h in reversed(handles):
            k32.CloseHandle(h)


def _save_wav_22k_atomic(
    path: Path,
    waveform,
    *,
    force: bool,
    protected_inputs: Sequence[Path],
    protected_ids: set[Tuple[int, int]],
) -> None:
    import secrets
    import soundfile as sf

    target = _guard_output_target(path, protected_inputs, protected_ids)
    audio = waveform.detach().float().cpu().squeeze()
    if audio.ndim != 1:
        audio = audio.mean(dim=0)
    data = audio.numpy()

    if os.name != "nt" and hasattr(os, "O_DIRECTORY") and hasattr(os, "O_NOFOLLOW"):
        with _open_pinned_posix_dir_fd(target.parent, create_missing=True) as dir_fd:
            with _posix_private_staging_dir(dir_fd) as (stage_fd, stage_name, stage_state):
                staged_name = "output.wav"
                fd = os.open(
                    staged_name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o666 if not force else 0o600,
                    dir_fd=stage_fd,
                )
                tmp_st = os.fstat(fd)
                tmp_id = (tmp_st.st_dev, tmp_st.st_ino)
                stage_state["unlink_id"] = tmp_id
                with os.fdopen(fd, "wb") as f:
                    sf.write(f, data, 22050, format="WAV", subtype="PCM_16")
                # Re-verify staged inode without opening any special file before publishing into dir_fd.
                staged_chk = _posix_stat_reg(stage_fd, staged_name)
                if (staged_chk.st_dev, staged_chk.st_ino) != tmp_id:
                    stage_state["unlink_id"] = None
                    stage_state["preserve_backup"] = True
                    raise RuntimeError("暫存輸出檔於發佈前遭到異常置換")
                try:
                    os.link(staged_name, target.name, src_dir_fd=stage_fd, dst_dir_fd=dir_fd)
                    pub_st = _posix_stat_reg(dir_fd, target.name)
                    if (pub_st.st_dev, pub_st.st_ino) != tmp_id:
                        raise RuntimeError(f"安全防護偵測到輸出路徑發佈後索引節點不符：{target}")
                    return
                except FileExistsError as exc:
                    if not force:
                        raise FileExistsError(
                            f"輸出檔已存在，為避免誤覆寫已停止：{target}（請加 --force 才允許覆寫）"
                        ) from exc
                except OSError as exc:
                    raise RuntimeError(f"原子建立輸出連結失敗，無法安全寫入：{target}（{exc}）") from exc

                ex_st = _posix_stat_reg(dir_fd, target.name)
                expected_id = (ex_st.st_dev, ex_st.st_ino)
                if expected_id in protected_ids:
                    raise RuntimeError(f"安全防護拒絕覆寫輸入或清單檔案：{target}")

                # Once exchanged, never auto-unlink stage_fd/output.wav unless post-exchange checks confirm expected_id.
                stage_state["unlink_id"] = None
                try:
                    _posix_exchange_in_dir(stage_fd, staged_name, dir_fd, target.name)
                except FileNotFoundError:
                    stage_state["unlink_id"] = tmp_id
                    os.link(staged_name, target.name, src_dir_fd=stage_fd, dst_dir_fd=dir_fd)
                    pub_st = _posix_stat_reg(dir_fd, target.name)
                    if (pub_st.st_dev, pub_st.st_ino) != tmp_id:
                        raise RuntimeError(f"安全防護偵測到輸出路徑發佈後索引節點不符：{target}")
                    return
                except NotImplementedError as exc:
                    stage_state["unlink_id"] = tmp_id
                    raise RuntimeError(
                        f"此 POSIX 系統／檔案系統不支援原子交換（renameat2 / renameatx_np），為避免競態誤覆寫已停止：{target}"
                    ) from exc
                except OSError:
                    stage_state["preserve_backup"] = True
                    raise

                # Inspect old target now isolated in 0700 stage_fd without opening devices/FIFOs.
                rollback_reason: Optional[str] = None
                try:
                    old_st = _posix_stat_reg(stage_fd, staged_name)
                    old_id = (old_st.st_dev, old_st.st_ino)
                    if old_id in protected_ids:
                        rollback_reason = f"安全防護偵測到置換目標受保護：{target}"
                    elif old_id != expected_id:
                        rollback_reason = f"安全防護偵測到置換目標於交換瞬間遭到調換（inode 不符）：{target}"
                    else:
                        new_st = _posix_stat_reg(dir_fd, target.name)
                        if (new_st.st_dev, new_st.st_ino) != tmp_id:
                            rollback_reason = f"安全防護偵測到交換後目標並非本次輸出檔：{target}"
                except (OSError, RuntimeError) as exc:
                    rollback_reason = f"安全防護偵測到置換目標為符號連結或非常規檔案（{exc}）：{target}"

                if rollback_reason is not None:
                    try:
                        _posix_exchange_in_dir(dir_fd, target.name, stage_fd, staged_name)
                        restored_st = _posix_stat_reg(dir_fd, target.name)
                        swapped_back_tmp = _posix_stat_reg(stage_fd, staged_name)
                        if (restored_st.st_dev, restored_st.st_ino) != expected_id or (
                            swapped_back_tmp.st_dev,
                            swapped_back_tmp.st_ino,
                        ) != tmp_id:
                            stage_state["preserve_backup"] = True
                            raise RuntimeError(f"{rollback_reason}；嘗試還原後內容不符")
                        stage_state["unlink_id"] = tmp_id
                    except (OSError, RuntimeError) as rb_exc:
                        stage_state["preserve_backup"] = True
                        raise RuntimeError(
                            f"{rollback_reason}，且原子還原失敗（{rb_exc}）；舊檔已安全保留於 {target.parent / stage_name / staged_name}"
                        ) from rb_exc
                    raise RuntimeError(f"{rollback_reason}，已確認原子還原原檔")

                stage_state["unlink_id"] = expected_id
                return

    import msvcrt
    import secrets

    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    dir_flag = getattr(stat, "FILE_ATTRIBUTE_DIRECTORY", 0x0010)
    with _pin_windows_dir_handles(target.parent, create_missing=True) as ctx:
        k32, ntdll, wintypes, us_cls, oa_cls, io_cls, info_cls, handles, _paths, assert_pinned = ctx
        h_dir = handles[-1]
        invalid = wintypes.HANDLE(-1).value
        tmp_name = f".tmp_vc_{secrets.token_hex(6)}.wav"
        us_tmp, _bt = _win_make_ustr(us_cls, tmp_name)
        oa_tmp = oa_cls(ctypes.sizeof(oa_cls), h_dir, ctypes.pointer(us_tmp), 0x40, None, None)
        iosb = io_cls()
        h_tmp = wintypes.HANDLE()
        # GENERIC_READ | GENERIC_WRITE | DELETE | SYNCHRONIZE = 0xC0110000; ShareAccess=0; FILE_CREATE=2;
        # FILE_NON_DIRECTORY_FILE | FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT = 0x00200060
        st = int(
            ntdll.NtCreateFile(
                ctypes.byref(h_tmp),
                0xC0110000,
                ctypes.byref(oa_tmp),
                ctypes.byref(iosb),
                None,
                0x80,
                0,
                2,
                0x00200060,
                None,
                0,
            )
        ) & 0xFFFFFFFF
        if st != 0 or not h_tmp.value or h_tmp.value == invalid:
            raise RuntimeError(f"無法建立暫存輸出檔（NTSTATUS 0x{st:08x}）：{target.parent / tmp_name}")

        committed_or_deleted = False
        try:
            proc = k32.GetCurrentProcess()
            h_dup = wintypes.HANDLE()
            if not k32.DuplicateHandle(proc, h_tmp.value, proc, ctypes.byref(h_dup), 0, False, 2):
                raise OSError(ctypes.get_last_error(), "DuplicateHandle failed")
            fd = -1
            try:
                fd = msvcrt.open_osfhandle(h_dup.value, os.O_WRONLY)
                with os.fdopen(fd, "wb") as f:
                    fd = -1
                    sf.write(f, data, 22050, format="WAV", subtype="PCM_16")
            except Exception:
                if fd >= 0:
                    os.close(fd)
                elif h_dup.value:
                    k32.CloseHandle(h_dup.value)
                raise

            assert_pinned()
            # First try atomic rename with ReplaceIfExists=False relative to pinned h_dir.
            st_ren = _win_rename_handle_relative(ntdll, io_cls, h_tmp.value, h_dir, target.name, replace=False)
            if st_ren == 0:
                committed_or_deleted = True
                return

            # STATUS_OBJECT_NAME_COLLISION (0xc0000035) or STATUS_ACCESS_DENIED if existing cannot be overwritten
            if st_ren == 0xC0000035 and not force:
                raise FileExistsError(
                    f"輸出檔已存在，為避免誤覆寫已停止：{target}（請加 --force 才允許覆寫）"
                )
            if st_ren != 0xC0000035 or not force:
                raise RuntimeError(f"原子寫入輸出檔失敗（NTSTATUS 0x{st_ren:08x}）：{target}")

            # --force & target exists: open existing target exclusively (ShareAccess=0, FILE_OPEN_REPARSE_POINT) before touching.
            us_ex, _be = _win_make_ustr(us_cls, target.name)
            oa_ex = oa_cls(ctypes.sizeof(oa_cls), h_dir, ctypes.pointer(us_ex), 0x40, None, None)
            h_ex = wintypes.HANDLE()
            # DELETE | SYNCHRONIZE | FILE_READ_ATTRIBUTES = 0x00110080; ShareAccess=0; FILE_OPEN=1
            st_ex = int(
                ntdll.NtCreateFile(
                    ctypes.byref(h_ex),
                    0x00110080,
                    ctypes.byref(oa_ex),
                    ctypes.byref(iosb),
                    None,
                    0x80,
                    0,
                    1,
                    0x00200020,
                    None,
                    0,
                )
            ) & 0xFFFFFFFF
            if st_ex != 0 or not h_ex.value or h_ex.value == invalid:
                raise RuntimeError(f"無法獨佔開啟既有的輸出檔以進行安全覆寫（NTSTATUS 0x{st_ex:08x}）：{target}")

            try:
                ex_attrs = _win_query_handle_attrs(k32, info_cls, h_ex.value, target)
                if ex_attrs & reparse_flag:
                    raise RuntimeError(f"安全防護拒絕覆寫符號連結／聯接點：{target}")
                if ex_attrs & dir_flag:
                    raise RuntimeError(f"安全防護拒絕覆寫同名目錄：{target}")
                ex_id = _win_handle_file_id(h_ex.value, k32, wintypes)
                if ex_id in protected_ids:
                    raise RuntimeError(f"安全防護拒絕覆寫本批輸入或清單檔案：{target}")

                assert_pinned()
                bak_name = f".bak_vc_{secrets.token_hex(6)}.wav"
                st_bak = _win_rename_handle_relative(ntdll, io_cls, h_ex.value, h_dir, bak_name, replace=False)
                if st_bak != 0:
                    raise RuntimeError(f"無法安全移置舊輸出檔（NTSTATUS 0x{st_bak:08x}）：{target}")

                st_fin = _win_rename_handle_relative(ntdll, io_cls, h_tmp.value, h_dir, target.name, replace=False)
                if st_fin != 0:
                    st_restore = _win_rename_handle_relative(ntdll, io_cls, h_ex.value, h_dir, target.name, replace=False)
                    if st_restore == 0:
                        raise RuntimeError(f"安全覆寫輸出檔失敗並已還原舊檔（{_win_ntstatus_reason(st_fin)}）：{target}")
                    raise RuntimeError(
                        f"安全覆寫輸出檔失敗（{_win_ntstatus_reason(st_fin)}），且無法還原原檔名"
                        f"（{_win_ntstatus_reason(st_restore)}），原內容已保留於：{target.parent / bak_name}"
                    )

                st_del = _win_delete_by_handle(ntdll, io_cls, h_ex.value)
                if st_del != 0:
                    logging.warning("新檔已寫入 %s，但舊備份 %s 標記刪除失敗（%s）", target, bak_name, _win_ntstatus_reason(st_del))
                committed_or_deleted = True
            finally:
                k32.CloseHandle(h_ex.value)
        finally:
            if not committed_or_deleted:
                _win_delete_by_handle(ntdll, io_cls, h_tmp.value)
            k32.CloseHandle(h_tmp.value)


@contextmanager
def _scoped_ort_session_guard(cuda_idx: Optional[int]) -> Iterator[None]:
    """Bind ORT speech_tokenizer_session directly to cuda_idx or CPU during CosyVoiceFrontEnd init."""
    import onnxruntime

    orig_cls = onnxruntime.InferenceSession

    class _GuardedInferenceSession(orig_cls):  # type: ignore[misc, valid-type]
        def __init__(self, path_or_bytes, sess_options=None, providers=None, **kwargs):
            req_providers = providers
            if cuda_idx is None:
                req_providers = ["CPUExecutionProvider"]
            elif providers and any(
                (p[0] if isinstance(p, tuple) else p) == "CUDAExecutionProvider" for p in providers
            ):
                req_providers = [("CUDAExecutionProvider", {"device_id": cuda_idx})]
            super().__init__(path_or_bytes, sess_options=sess_options, providers=req_providers, **kwargs)
            if cuda_idx is not None and providers and any(
                (p[0] if isinstance(p, tuple) else p) == "CUDAExecutionProvider" for p in providers
            ):
                if "CUDAExecutionProvider" not in self.get_providers():
                    raise RuntimeError(f"ONNXRuntime 未能於 cuda:{cuda_idx} 啟用 CUDAExecutionProvider。")
                self.disable_fallback()

    onnxruntime.InferenceSession = _GuardedInferenceSession  # type: ignore[misc]
    try:
        yield
    finally:
        onnxruntime.InferenceSession = orig_cls  # type: ignore[misc]


def _run(args: argparse.Namespace) -> int:
    max_sec = _parse_int_range(args.max_sec, "--max-sec", 1, 30)
    ref_sec = _parse_int_range(args.ref_sec, "--ref-sec", 1, 15)
    target_device = args.device.strip().lower()

    if not args.hardware_check and (target_device == "cpu") != bool(args.allow_cpu):
        print(
            "[blocked] 使用 CPU 換聲必須成對傳入 `--allow-cpu --device cpu`；\n"
            "         否則請維持預設純雲端 Google Flow @語音或使用支援 CUDA 的顯示卡。",
            file=sys.stderr,
        )
        return 2

    if target_device == "cpu" and args.allow_cpu:
        # Must mask CUDA before importing torch / onnxruntime inside hardware_check.collect_report.
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

    import hardware_check  # noqa: E402

    report = hardware_check.collect_report(
        REPO_ROOT,
        ignore_gpu=args.ignore_gpu,
        target_device=target_device,
        breezy_dir=args.breezy_dir,
        vc_model_dir=args.vc_model_dir,
    )
    if args.hardware_check:
        print(hardware_check.render_report_text(report))
        return 0

    vc_info = report["cosy_vc"]
    if target_device != "cpu":
        if report["selected_gpu"] is None or vc_info["recommendation"] == "pure_flow_recommended":
            print(hardware_check.render_report_text(report), file=sys.stderr)
            print(
                "\n[blocked] 選定裝置無法滿足 cosy_vc（BreezyVoice）最低 2 GiB CUDA 顯存門檻（不自動退回 CPU）。\n"
                "         建議採 Google Flow 雲端固定語音，或明確成對加上 `--allow-cpu --device cpu` 才允許 CPU 執行。",
                file=sys.stderr,
            )
            return 2
        if not report["torch_cuda"]:
            print(
                "[blocked] 偵測到 NVIDIA GPU，但目前 Python 的 PyTorch 未啟用 CUDA；已停止（不自動退回 CPU）。",
                file=sys.stderr,
            )
            return 2

    if vc_info["missing_required_packages"]:
        print(
            "[error] 缺少 cosy_vc（BreezyVoice）必要套件："
            + ", ".join(vc_info["missing_required_packages"])
            + "\n請使用已安裝 BreezyVoice 相依的 Python 3.10 環境執行（參考 docs/hardware.md）。",
            file=sys.stderr,
        )
        return 1

    if target_device != "cpu" and not vc_info["ort_cuda"]:
        print(
            "[blocked] PyTorch CUDA 可用，但目前 onnxruntime 未提供 CUDAExecutionProvider（無法確認 GPU Tokenizer 加速，不靜默退回 CPU）。\n"
            "         請改裝 `onnxruntime-gpu==1.23.2`，或明確成對加上 `--allow-cpu --device cpu` 以純 CPU 模式執行。",
            file=sys.stderr,
        )
        return 2

    if vc_info["missing_files"]:
        print(
            "[error] 找不到完整的 BreezyVoice 程式碼或模型資料夾："
            + ", ".join(vc_info["missing_files"])
            + "\n請指定 --breezy-dir 與 --vc-model-dir，或設定環境變數 BREEZYVOICE_DIR / BREEZYVOICE_MODEL_DIR（參考 docs/hardware.md）。",
            file=sys.stderr,
        )
        return 1

    jobs, protected_inputs, protected_ids = _load_jobs(args)
    code_dir = Path(vc_info["local_files"]["code_dir"])
    model_dir = Path(vc_info["local_files"]["vc_model_dir"])

    if args.dry_run:
        print("[dry-run] 硬體與 BreezyVoice 檔案驗證通過：")
        print(f"  device       : {target_device}")
        print(f"  breezy_dir   : {code_dir}")
        print(f"  vc_model_dir : {model_dir}")
        print(f"  待換聲筆數   : {len(jobs)} 筆（max_sec={max_sec}, ref_sec={ref_sec}）")
        return 0

    for extra_path in (code_dir, code_dir / "third_party" / "Matcha-TTS"):
        if str(extra_path) not in sys.path:
            sys.path.insert(0, str(extra_path))
    _install_tn_stub_if_missing()

    import torch
    import torchaudio.functional as AF
    from hyperpyyaml import load_hyperpyyaml
    from cosyvoice.cli.frontend import CosyVoiceFrontEnd
    from cosyvoice.cli.model import CosyVoiceModel

    if target_device == "cpu":
        run_device = torch.device("cpu")
        cuda_idx = None
    else:
        cuda_idx = hardware_check.parse_cuda_index(target_device) or 0
        torch.cuda.set_device(cuda_idx)
        run_device = torch.device(f"cuda:{cuda_idx}")

    logging.info("載入 BreezyVoice 換聲引擎（device=%s, model=%s）...", run_device, model_dir)
    with open(model_dir / "cosyvoice.yaml", "r", encoding="utf-8") as f:
        cfg = load_hyperpyyaml(f)
    with _scoped_ort_session_guard(cuda_idx):
        frontend = CosyVoiceFrontEnd(
            cfg["get_tokenizer"],
            cfg["feat_extractor"],
            str(model_dir),
            str(model_dir / "campplus.onnx"),
            str(model_dir / "speech_tokenizer_v1.onnx"),
            str(model_dir / "spk2info.pt"),
            False,
            cfg["allowed_special"],
        )
    frontend.device = run_device
    model = CosyVoiceModel(cfg["llm"], cfg["flow"], cfg["hift"])
    model.device = run_device
    model.load(str(model_dir / "llm.pt"), str(model_dir / "flow.pt"), str(model_dir / "hift.pt"))

    ref_cache: Dict[Path, tuple[Any, Any, Any, Any, Any]] = {}
    for idx, job in enumerate(jobs, 1):
        started = time.perf_counter()
        ref_path = job["ref"]
        if ref_path not in ref_cache:
            r16 = _load_mono_16k(ref_path, ref_sec)
            r22 = AF.resample(r16, 16000, 22050)
            tok, tok_len = frontend._extract_speech_token(r16)
            feat, feat_len = frontend._extract_speech_feat(r22)
            # flow 模型每 50 tokens 對應 22050/256 幀梅爾頻譜（約 1.72 倍），不對齊會裁切句首。
            n = min(tok.shape[1], int(feat.shape[1] * 50 * 256 / 22050))
            fl = int(n / 50 * 22050 / 256)
            if n < 1 or fl < 1:
                raise ValueError(f"參考音檔過短，無法擷取有效語音特徵: {ref_path}")
            ref_cache[ref_path] = (
                tok[:, :n],
                torch.tensor([n], dtype=torch.int32),
                feat[:, :fl],
                torch.tensor([fl], dtype=torch.int32),
                frontend._extract_spk_embedding(r16),
            )
        ptok, ptok_len, pfeat, pfeat_len, emb = ref_cache[ref_path]
        s16 = _load_mono_16k(job["src"], max_sec)
        stok, stok_len = frontend._extract_speech_token(s16)
        with torch.inference_mode():
            mel = model.flow.inference(
                token=stok.to(run_device),
                token_len=stok_len.to(run_device),
                prompt_token=ptok.to(run_device),
                prompt_token_len=ptok_len.to(run_device),
                prompt_feat=pfeat.to(run_device),
                prompt_feat_len=pfeat_len.to(run_device),
                embedding=emb.to(run_device),
            )
            wav = model.hift.inference(mel=mel).cpu()
        _save_wav_22k_atomic(
            job["out"],
            wav,
            force=args.force,
            protected_inputs=protected_inputs,
            protected_ids=protected_ids,
        )
        src_sec = s16.shape[1] / 16000.0
        out_sec = wav.shape[-1] / 22050.0
        elapsed = time.perf_counter() - started
        print(
            f"[ok] [{idx}/{len(jobs)}] {job['out']} | {src_sec:.2f}s -> {out_sec:.2f}s (22050Hz) | 耗時 {elapsed:.2f}s"
        )
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    _configure_stdio()
    logging.basicConfig(level=logging.INFO, format="[cosy_vc] %(message)s")

    parser = argparse.ArgumentParser(description="免 ComfyUI 獨立版 BreezyVoice / cosy_vc 換聲命令列工具")
    parser.add_argument("--hardware-check", action="store_true", help="只執行硬體與 BreezyVoice 環境檢查並印出建議")
    parser.add_argument("--ignore-gpu", action="store_true", help="模擬無 GPU 環境（測試硬體保護用）")
    parser.add_argument("--allow-cpu", action="store_true", help="須與 --device cpu 成對使用，明確授權純 CPU 換聲")
    parser.add_argument("--dry-run", action="store_true", help="只驗證環境、BreezyVoice 檔案與輸入清單，不載入模型")
    parser.add_argument("--breezy-dir", default=None, help="BreezyVoice 程式碼資料夾（含 cosyvoice/ 與 third_party/Matcha-TTS）")
    parser.add_argument("--vc-model-dir", default=None, help="BreezyVoice 模型資料夾（含 cosyvoice.yaml、flow.pt、hift.pt 等）")
    parser.add_argument("--device", default="auto", help="運算裝置（auto / cuda:0 / cpu）")
    parser.add_argument("--force", action="store_true", help="允許覆寫既有輸出檔案（仍禁止覆寫本批輸入與清單檔）")
    parser.add_argument("--max-sec", default=DEFAULT_MAX_SEC, help="來源音檔最長處理秒數（1–30 秒）")
    parser.add_argument("--ref-sec", default=DEFAULT_REF_SEC, help="參考音色最長提示秒數（1–15 秒）")

    parser.add_argument("--jobs", default=None, help="批次換聲 JSON 清單（[{\"src\":..., \"ref\":..., \"out\":...}]）")
    parser.add_argument("--src", default=None, help="單句來源人聲 WAV 路徑（保留時間與語調）")
    parser.add_argument("--ref", default=None, help="單句目標音色參考 WAV 路徑")
    parser.add_argument("--out", default=None, help="單句輸出 22050 Hz WAV 路徑")
    args = parser.parse_args(argv)
    try:
        return _run(args)
    except SystemExit:
        raise
    except (RuntimeError, FileExistsError, OSError, ValueError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
