#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""キーマップと変換表の静的整合を確認する（Renode 不要）。

確認範囲:
  - 全レイヤーのバインド数がキー数（46）と一致
  - 物理レイアウトのキー数が 46
  - マトリクス変換表の項目数が 46
  - Esc コンボ（位置 0 1）と studio_unlock が存在

使い方:
    python3 scripts/check_keymap.py [リポジトリルート | config | キーマップファイル]

引数なしはスクリプト位置からルートを決める。キーマップファイル
（config/CLine46.keymap）を渡した場合は、その2つ上をルートとする。
ファイル名の大文字小文字が違っていても、正しい config/CLine46.keymap を読む。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

EXPECTED_KEYS = 46


def extract_block(text: str, start: int) -> str:
    """start 以降の最初の { ... } ブロックを返す。"""
    open_index = text.index("{", start)
    depth = 0
    for index in range(open_index, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[open_index : index + 1]
    raise ValueError("閉じ括弧が無い")


def count_bindings(block: str) -> int:
    match = re.search(r"bindings\s*=\s*<(.*?)>;", block, re.DOTALL)
    if not match:
        return 0
    return len(re.findall(r"&[A-Za-z_][\w]*", match.group(1)))


def resolve_root(arg: str | None) -> Path:
    if arg is None:
        return Path(__file__).resolve().parent.parent
    path = Path(arg)
    if path.suffix.lower() == ".keymap":
        # config/CLine46.keymap 形式。名前の大小は問わずルートだけ使う。
        return path.parent.parent
    if path.name == "config":
        return path.parent
    return path


def main() -> int:
    root = resolve_root(sys.argv[1] if len(sys.argv) > 1 else None)
    keymap_path = root / "config/CLine46.keymap"
    if not keymap_path.is_file():
        print(f"失敗: {keymap_path} が無い", file=sys.stderr)
        return 1
    keymap = keymap_path.read_text()
    dtsi = (root / "boards/shields/CLine46/CLine46.dtsi").read_text()
    failures: list[str] = []

    keymap_block = extract_block(keymap, keymap.index("keymap {"))
    # インデントに依存せず、keymap 直下の子ノードだけを拾う。
    layers = []
    depth = 0
    for match in re.finditer(r"(\w+)\s*\{|\}", keymap_block):
        token = match.group(0)
        if token == "}":
            depth -= 1
        else:
            if depth == 0:
                layers.append(match.group(1))
            depth += 1
    if not layers:
        failures.append("レイヤーが検出できない")
    print(f"レイヤー {len(layers)} 件: {layers}")
    for name in layers:
        block = extract_block(keymap_block, keymap_block.index(f"{name} {{"))
        count = count_bindings(block)
        status = "OK  " if count == EXPECTED_KEYS else "NG  "
        print(f"{status} {name}: バインド {count}")
        if count != EXPECTED_KEYS:
            failures.append(f"{name} のバインド数が {count}")

    physical = len(re.findall(r"&key_physical_attrs", dtsi))
    print(f"{'OK  ' if physical == EXPECTED_KEYS else 'NG  '} 物理レイアウト: キー {physical}")
    if physical != EXPECTED_KEYS:
        failures.append(f"物理レイアウトのキー数が {physical}")

    transform = extract_block(dtsi, dtsi.index("default_transform:"))
    entries = len(re.findall(r"RC\(\d+,\d+\)", transform))
    print(f"{'OK  ' if entries == EXPECTED_KEYS else 'NG  '} 変換表: 項目 {entries}")
    if entries != EXPECTED_KEYS:
        failures.append(f"変換表の項目数が {entries}")

    if "key-positions = <0 1>" not in keymap:
        failures.append("Esc コンボ（位置 0 1）が無い")
    if "&studio_unlock" not in keymap:
        failures.append("studio_unlock が無い")

    if failures:
        print(f"\n失敗: {failures}", file=sys.stderr)
        return 1
    print("\n成功: キーマップ整合は問題なし")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
