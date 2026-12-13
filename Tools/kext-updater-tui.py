#!/usr/bin/env python3
"""
TUI Kext Updater untuk OpenCore EFI (macOS).
Alur:
1. Pilih folder EFI (otomatis mendeteksi /Volumes dan $HOME, atau input manual).
2. Cek versi kext lokal vs rilis terbaru GitHub (tanpa API rate limit).
3. Update otomatis kext yang punya versi baru dengan backup terlebih dahulu.
"""

import curses
import datetime
import os
import plistlib
import re
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

# Mapping: nama_kext -> (owner/repo, regex_nama_zip_release)
KEXT_MAP = {
    "Lilu.kext": ("acidanthera/Lilu", r"Lilu-.*-RELEASE\.zip"),
    "VirtualSMC.kext": ("acidanthera/VirtualSMC", r"VirtualSMC-.*-RELEASE\.zip"),
    "SMCProcessor.kext": ("acidanthera/VirtualSMC", r"VirtualSMC-.*-RELEASE\.zip"),
    "SMCBatteryManager.kext": ("acidanthera/VirtualSMC", r"VirtualSMC-.*-RELEASE\.zip"),
    "AppleALC.kext": ("acidanthera/AppleALC", r"AppleALC-.*-RELEASE\.zip"),
    "RestrictEvents.kext": ("acidanthera/RestrictEvents", r"RestrictEvents-.*-RELEASE\.zip"),
    "NVMeFix.kext": ("acidanthera/NVMeFix", r"NVMeFix-.*-RELEASE\.zip"),
    "BrightnessKeys.kext": ("acidanthera/BrightnessKeys", r"BrightnessKeys-.*-RELEASE\.zip"),
    "CPUFriend.kext": ("acidanthera/CPUFriend", r"CPUFriend-.*-RELEASE\.zip"),
    "CpuTscSync.kext": ("acidanthera/CpuTscSync", r"CpuTscSync-.*-RELEASE\.zip"),
    "VoodooPS2Controller.kext": ("acidanthera/VoodooPS2", r"VoodooPS2Controller-.*-RELEASE\.zip"),
    "BlueToolFixup.kext": ("acidanthera/BrcmPatchRAM", r"BrcmPatchRAM-.*-RELEASE\.zip"),
    "VoodooI2C.kext": ("VoodooI2C/VoodooI2C", r"VoodooI2C-.*\.zip"),
    "IntelBluetoothFirmware.kext": (
        "OpenIntelWireless/IntelBluetoothFirmware",
        r"IntelBluetoothFirmware-.*\.zip",
    ),
    "WhateverXe.kext": ("b00t0x/WhateverXe", r"WhateverXe-.*-Release\.zip"),
    "AMFIAnchor.kext": ("b00t0x/AMFIAnchor", r"AMFIAnchor-.*-Release\.zip"),
    "S0ixStandby.kext": ("labrouss/S0ixStandby", r"S0ixStandby-.*-Release\.zip"),
    "DeepIdleInputWake.kext": ("labrouss/S0ixStandby", r"DeepIdleInputWake-.*-Release\.zip"),
    "TGLDmic.kext": ("labrouss/TGLDmic", r"TGLDmic-.*-Release\.zip"),
    "SimpleHDA.kext": ("laobamac/SimpleHDA", r"SimpleHDA-.*-RELEASE\.zip"),
    "RealtekUVCFix.kext": ("trungkiengrxer/RealtekUVCFix", r"RealtekUVCFix-.*-Release\.zip"),
    "ForbiddenItlwm.kext": ("retropineaple/ForbiddenItlwm", r"ForbiddenItlwm.*\.zip"),
}


def find_efi_folders():
    candidates = []
    search_roots = [Path("/Volumes"), Path.home()]
    for root in search_roots:
        if not root.exists():
            continue
        try:
            for entry in sorted(root.iterdir()):
                if not entry.is_dir() or entry.name.startswith("."):
                    continue
                kext_dir = entry / "EFI" / "OC" / "Kexts"
                if kext_dir.is_dir():
                    candidates.append(str(kext_dir))
                # Cek satu level lebih dalam di $HOME (misal folder backup)
                if root == Path.home():
                    try:
                        for sub in sorted(entry.iterdir()):
                            if sub.is_dir() and (sub / "EFI" / "OC" / "Kexts").is_dir():
                                candidates.append(str(sub / "EFI" / "OC" / "Kexts"))
                    except PermissionError:
                        pass
        except PermissionError:
            pass
    # Hapus duplikat sambil menjaga urutan
    return list(dict.fromkeys(candidates))


def parse_version(ver_str):
    cleaned = ver_str.lstrip("vV").split("-")[0]
    parts = []
    for p in cleaned.split("."):
        m = re.match(r"^(\d+)", p)
        parts.append(int(m.group(1)) if m else 0)
    return tuple(parts)


def is_update_available(local_ver, latest_tag):
    return parse_version(latest_tag) > parse_version(local_ver)


def get_local_version(kext_path: Path):
    plist_path = kext_path / "Contents" / "Info.plist"
    if not plist_path.exists():
        return "?"
    try:
        with open(plist_path, "rb") as f:
            data = plistlib.load(f)
        return str(data.get("CFBundleVersion", "?"))
    except Exception:
        return "?"


def get_latest_tag(repo: str, cache: dict):
    if repo in cache:
        return cache[repo]
    url = f"https://github.com/{repo}/releases/latest"
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "KextUpdaterTUI/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            final_url = resp.geturl()
        tag = final_url.rstrip("/").split("/")[-1]
        if tag == "latest":
            tag = ""
    except Exception:
        tag = ""
    cache[repo] = tag
    return tag


def find_zip_asset(repo: str, tag: str, pattern: str):
    url = f"https://github.com/{repo}/releases/expanded_assets/{tag}"
    req = urllib.request.Request(url, headers={"User-Agent": "KextUpdaterTUI/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        html = resp.read().decode("utf-8", errors="ignore")
    hrefs = re.findall(r'href="([^"]+\.zip)"', html)
    for href in hrefs:
        if re.search(pattern, href):
            return "https://github.com" + href
    return None


def safe_addstr(stdscr, y, x, text, attr=0):
    h, w = stdscr.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    max_len = w - x - 1
    if max_len <= 0:
        return
    try:
        stdscr.addnstr(y, x, text, max_len, attr)
    except curses.error:
        pass


def draw_header(stdscr, title, subtitle=""):
    h, w = stdscr.getmaxyx()
    safe_addstr(stdscr, 0, 0, " " * (w - 1), curses.color_pair(5) | curses.A_BOLD)
    safe_addstr(stdscr, 0, 2, title, curses.color_pair(5) | curses.A_BOLD)
    if subtitle:
        safe_addstr(stdscr, 1, 2, subtitle, curses.A_DIM)
    safe_addstr(stdscr, 2, 0, "─" * (w - 1), curses.A_DIM)


def prompt_manual_path(stdscr):
    curses.echo()
    curses.curs_set(1)
    h, w = stdscr.getmaxyx()
    safe_addstr(stdscr, h - 3, 2, "Masukkan path folder EFI atau Kexts (Enter untuk batal):", curses.A_BOLD)
    safe_addstr(stdscr, h - 2, 2, "> " + " " * (w - 6))
    stdscr.move(h - 2, 4)
    stdscr.refresh()
    raw = stdscr.getstr(h - 2, 4, max(10, w - 8)).decode("utf-8", errors="ignore").strip()
    curses.noecho()
    curses.curs_set(0)
    if not raw:
        return None
    p = Path(raw).expanduser()
    if (p / "EFI" / "OC" / "Kexts").is_dir():
        return str(p / "EFI" / "OC" / "Kexts")
    if (p / "OC" / "Kexts").is_dir():
        return str(p / "OC" / "Kexts")
    if p.is_dir():
        return str(p)
    return None


def select_efi_screen(stdscr):
    idx = 0
    msg = ""
    folders = find_efi_folders()
    while True:
        stdscr.clear()
        h, w = stdscr.getmaxyx()
        draw_header(
            stdscr,
            "OpenCore Kext Updater (TUI)",
            "Langkah 1/2: Pilih folder EFI/OC/Kexts yang ingin dicek",
        )
        items = folders + ["[+] Input path folder EFI secara manual..."]
        if idx >= len(items):
            idx = len(items) - 1

        for i, item in enumerate(items):
            y = 4 + i
            if y >= h - 3:
                break
            prefix = " > " if i == idx else "   "
            attr = curses.color_pair(5) | curses.A_BOLD if i == idx else curses.A_NORMAL
            safe_addstr(stdscr, y, 2, f"{prefix}{item}", attr)

        if msg:
            safe_addstr(stdscr, h - 3, 2, msg, curses.color_pair(3))
        safe_addstr(
            stdscr,
            h - 1,
            2,
            "[↑/↓] Pilih   [Enter] Lanjut   [r] Refresh daftar   [q] Keluar",
            curses.A_DIM,
        )
        stdscr.refresh()

        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            return None
        elif key in (curses.KEY_UP, ord("k")):
            idx = (idx - 1) % len(items)
        elif key in (curses.KEY_DOWN, ord("j")):
            idx = (idx + 1) % len(items)
        elif key in (ord("r"), ord("R")):
            folders = find_efi_folders()
            msg = f"Daftar diperbarui ({len(folders)} folder ditemukan)."
        elif key in (10, 13, curses.KEY_ENTER):
            if idx == len(items) - 1:
                manual = prompt_manual_path(stdscr)
                if manual:
                    return manual
                msg = "Path tidak valid atau dibatalkan."
            else:
                return items[idx]


def check_kexts_screen(stdscr, kext_dir: str):
    kdir = Path(kext_dir)
    kexts = sorted([p for p in kdir.iterdir() if p.is_dir() and p.name.endswith(".kext")], key=lambda p: p.name.lower())
    repo_cache = {}
    results = []

    # Langkah 2: Scan dengan progress bar
    total = len(kexts)
    for i, kp in enumerate(kexts, start=1):
        stdscr.clear()
        h, w = stdscr.getmaxyx()
        draw_header(stdscr, "OpenCore Kext Updater (TUI)", f"Folder: {kext_dir}")
        safe_addstr(stdscr, 4, 2, f"Memeriksa ({i}/{total}): {kp.name} ...", curses.A_BOLD)
        bar_w = max(10, min(50, w - 10))
        filled = int(bar_w * i / max(1, total))
        safe_addstr(stdscr, 6, 2, "[" + "#" * filled + "-" * (bar_w - filled) + "]", curses.color_pair(4))
        stdscr.refresh()

        local_ver = get_local_version(kp)
        if kp.name not in KEXT_MAP:
            results.append((kp.name, local_ver, "-", "SKIP", "", ""))
            continue

        repo, pattern = KEXT_MAP[kp.name]
        latest_tag = get_latest_tag(repo, repo_cache)
        if not latest_tag:
            results.append((kp.name, local_ver, "error", "ERR", repo, pattern))
        elif is_update_available(local_ver, latest_tag):
            results.append((kp.name, local_ver, latest_tag, "UPDATE", repo, pattern))
        else:
            results.append((kp.name, local_ver, latest_tag, "OK", repo, pattern))

    # Tampilkan hasil & menu aksi
    scroll = 0
    status_msg = ""
    while True:
        stdscr.clear()
        h, w = stdscr.getmaxyx()
        updates = [r for r in results if r[3] == "UPDATE"]
        draw_header(
            stdscr,
            "OpenCore Kext Updater (TUI)",
            f"Folder: {kext_dir} | Total: {len(results)} | Update tersedia: {len(updates)}",
        )
        safe_addstr(
            stdscr,
            3,
            2,
            f"{'KEXT':<30} {'LOKAL':<10} {'TERBARU':<14} {'STATUS'}",
            curses.A_BOLD | curses.A_UNDERLINE,
        )

        view_h = max(1, h - 8)
        max_scroll = max(0, len(results) - view_h)
        scroll = min(scroll, max_scroll)

        for row_i, item in enumerate(results[scroll : scroll + view_h]):
            name, lver, rver, st, _, _ = item
            y = 4 + row_i
            if st == "OK":
                color = curses.color_pair(1)
                label = "[OK]"
            elif st == "UPDATE":
                color = curses.color_pair(2) | curses.A_BOLD
                label = "[UPDATE TERSEDIA]"
            elif st == "ERR":
                color = curses.color_pair(3)
                label = "[GAGAL CEK]"
            else:
                color = curses.A_DIM
                label = "[CUSTOM/SKIP]"

            safe_addstr(stdscr, y, 2, f"{name:<30} {lver:<10} {rver:<14} ")
            safe_addstr(stdscr, y, 58, label, color)

        if status_msg:
            safe_addstr(stdscr, h - 3, 2, status_msg, curses.color_pair(4) | curses.A_BOLD)

        footer = "[↑/↓] Scroll   [u] Update Semua   [r] Cek Ulang   [b] Ganti EFI   [q] Keluar"
        safe_addstr(stdscr, h - 1, 2, footer, curses.A_DIM)
        stdscr.refresh()

        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            return "quit"
        elif key in (ord("b"), ord("B")):
            return "back"
        elif key in (ord("r"), ord("R")):
            return "recheck"
        elif key in (curses.KEY_UP, ord("k")):
            scroll = max(0, scroll - 1)
        elif key in (curses.KEY_DOWN, ord("j")):
            scroll = min(max_scroll, scroll + 1)
        elif key in (ord("u"), ord("U"), 10, 13, curses.KEY_ENTER):
            if not updates:
                status_msg = "Semua kext sudah versi terbaru, tidak ada yang perlu diupdate."
                continue
            status_msg = run_updates(stdscr, kdir, updates)
            # Perbarui tampilan versi lokal di tabel
            for idx_r, r in enumerate(results):
                if r[3] == "UPDATE":
                    new_lver = get_local_version(kdir / r[0])
                    new_st = "OK" if not is_update_available(new_lver, r[2]) else "UPDATE"
                    results[idx_r] = (r[0], new_lver, r[2], new_st, r[4], r[5])


def run_updates(stdscr, kdir: Path, updates):
    backup_dir = Path.home() / "EFI-Backups" / f"Kexts-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    updated_count = 0

    with tempfile.TemporaryDirectory(prefix="kext_tui_") as tmp:
        tmp_path = Path(tmp)
        for i, (name, lver, tag, _, repo, pattern) in enumerate(updates, start=1):
            stdscr.clear()
            draw_header(stdscr, "Memperbarui Kext...", f"Backup ke: {backup_dir}")
            safe_addstr(stdscr, 4, 2, f"[{i}/{len(updates)}] Mengunduh {name} ({tag})...", curses.A_BOLD)
            stdscr.refresh()

            try:
                zip_url = find_zip_asset(repo, tag, pattern)
                if not zip_url:
                    continue
                zip_file = tmp_path / f"{name}.zip"
                req = urllib.request.Request(zip_url, headers={"User-Agent": "KextUpdaterTUI/1.0"})
                with urllib.request.urlopen(req, timeout=60) as resp, open(zip_file, "wb") as out:
                    shutil.copyfileobj(resp, out)

                ext_dir = tmp_path / f"{name}_ext"
                with zipfile.ZipFile(zip_file, "r") as zf:
                    zf.extractall(ext_dir)

                found_kext = next(ext_dir.rglob(name), None)
                if not found_kext or not found_kext.is_dir():
                    continue

                target = kdir / name
                shutil.copytree(target, backup_dir / name, dirs_exist_ok=True)
                shutil.rmtree(target)
                shutil.copytree(found_kext, target)
                updated_count += 1
            except Exception:
                continue

    return f"Selesai! {updated_count}/{len(updates)} kext diupdate. Backup: {backup_dir.name}. Restart untuk efek."


def main(stdscr):
    curses.curs_set(0)
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_GREEN, -1)
    curses.init_pair(2, curses.COLOR_YELLOW, -1)
    curses.init_pair(3, curses.COLOR_RED, -1)
    curses.init_pair(4, curses.COLOR_CYAN, -1)
    curses.init_pair(5, curses.COLOR_BLACK, curses.COLOR_CYAN)

    while True:
        efi_dir = select_efi_screen(stdscr)
        if not efi_dir:
            break
        while True:
            action = check_kexts_screen(stdscr, efi_dir)
            if action == "recheck":
                continue
            elif action == "back":
                break
            else:
                return


if __name__ == "__main__":
    curses.wrapper(main)
