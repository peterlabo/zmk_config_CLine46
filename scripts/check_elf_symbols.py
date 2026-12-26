#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""LTO で機能が消えていないかを ELF / UF2 の文字列とシンボルで確認する。

使い方:
    python3 scripts/check_elf_symbols.py <zmk.elf|firmware.uf2> [--side right|left]

判定:
  - 必須文字列（カスタムサブシステム ID、平滑化プロセッサのデバイス名）が
    バイナリ内に無ければ失敗（exit 1）。
  - ELF の場合は nm / readelf があればシンボルも確認し、結果を表示する
    （LTO でローカルシンボル名が変わり得るため、シンボル欠落は警告止まり）。
  - UF2 はペイロード文字列のみ確認する（シンボルは無い）。

背景: サブシステム登録と入力プロセッサは iterable section / デバイス定義で
参照されるため、通常は LTO でも残る。ただし保証ではないため、CI で毎回
「残っていること」を機械的に確認する。
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

# 右手（Central）で有効なカスタムサブシステムのうち、ID が確認できているもの。
# 出典: 管理画面（updater-fork web/src）と web_firmware_updater.c。
# 診断系（device-info / watchdog / kscan-diagnostics / input-stream /
# fast-keymap）と settings-rpc は ID 未確認のため、パターン検出で報告のみ。
RIGHT_REQUIRED_STRINGS = [
    "cormoran_ble",  # BLE 管理
    "zmk__settings",  # Settings RPC（旧 UF2 で実在確認）
    "cormoran_rip",  # Runtime Input Processor
    "cormoran_custom_settings",  # Custom Settings
    "cormoran__runtime_macro",
    "cormoran__runtime_combo",
    "cormoran__os_detection",
    "simplelab__web_fw_updater",
    # 平滑化プロセッサ 3 インスタンス（overlay のノード名 = デバイス名）
    "zip_trackball_smoothing",
    "zip_gesture_smoothing",
    "zip_scroll_smoothing",
]

LEFT_REQUIRED_STRINGS = [
    "simplelab__web_fw_updater",
    "cline46",
]

# 左手にあってはならない右手専用サブシステム（左右取り違え検出）。
LEFT_FORBIDDEN_STRINGS = [
    "cormoran__runtime_macro",
    "cormoran__runtime_combo",
    "cormoran__os_detection",
    "zip_trackball_smoothing",
]

# ID 未確認のサブシステム候補。見つかったものを報告する（失敗にはしない）。
SUBSYSTEM_ID_PATTERN = re.compile(rb"[a-z][a-z0-9]*__?[a-z][a-z0-9_]{2,40}")

# ELF シンボルの候補（部分一致）。LTO で名前が変わり得るため警告止まり。
SYMBOL_HINTS = ["smoothing", "custom_subsystem", "web_firmware_updater"]


def extract_strings(data: bytes) -> set[str]:
    return {m.decode("ascii") for m in re.findall(rb"[\x20-\x7e]{4,}", data)}


def elf_symbols(path: Path) -> list[str] | None:
    for tool, args in (
        ("arm-none-eabi-nm", ["-a"]),
        ("llvm-nm", ["-a"]),
        ("nm", ["-a"]),
        ("readelf", ["-sW"]),
    ):
        exe = shutil.which(tool)
        if not exe:
            continue
        proc = subprocess.run(
            [exe, *args, str(path)], capture_output=True, text=True, timeout=120
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.splitlines()
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="zmk.elf または .uf2")
    parser.add_argument("--side", choices=["right", "left"], default="right")
    args = parser.parse_args()

    data = args.binary.read_bytes()
    strings = extract_strings(data)
    required = RIGHT_REQUIRED_STRINGS if args.side == "right" else LEFT_REQUIRED_STRINGS

    missing = [s for s in required if s not in strings]
    forbidden = LEFT_FORBIDDEN_STRINGS if args.side == "left" else []
    present_forbidden = [s for s in forbidden if s in strings]
    for s in forbidden:
        print(f"{'NG  ' if s in strings else 'OK  '} 禁止 {s}")
    for s in required:
        print(f"{'OK  ' if s in strings else 'MISS'} {s}")

    candidates = sorted(
        {
            m.decode("ascii")
            for m in SUBSYSTEM_ID_PATTERN.findall(data)
            if b"__" in m or m.startswith(b"cormoran_")
        }
    )
    print(f"\n検出したサブシステム ID 候補（{len(candidates)} 件）:")
    for c in candidates:
        print(f"  {c}")

    if args.binary.suffix == ".elf":
        symbols = elf_symbols(args.binary)
        if symbols is None:
            print("\n警告: nm / readelf が無くシンボル確認を省略")
        else:
            print(f"\nシンボル総数: {len(symbols)}")
            for hint in SYMBOL_HINTS:
                hits = [ln for ln in symbols if hint in ln]
                print(f"  {hint}: {len(hits)} 件")
                if not hits:
                    print(f"  警告: {hint} を含むシンボルが無い（LTO の改名の可能性）")

    if missing or present_forbidden:
        print(
            f"\n失敗: 必須文字列不足 {missing} / 禁止文字列混入 {present_forbidden}",
            file=sys.stderr,
        )
        return 1
    print("\n成功: 必須文字列は全て残っている")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
