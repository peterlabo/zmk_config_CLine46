#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Renode 上の右手 ELF で Studio RPC のカスタムサブシステム一覧を取得する。

実行（west ワークスペース内、zmk-west-commands 導入済み）:
    west zmk-renode-test tests/renode --mode usb \
        --elf build/<右手 artifact>/zephyr/zmk.elf

スモーク（起動・キー入力・GetDeviceInfo）の後にこのファイルが
`python3 subsystem_list_test.py -v` として実行される
（env 契約: ZMK_RENODE_MODE / ZMK_RENODE_ELF）。

目的: LTO 有効化後も 13 個のカスタムサブシステム登録が消えていないことを、
実機なしで確認する。list_custom_subsystems は unsecured なので
アンロック不要。

有線分割（wired-split）について:
  ハーネスの wired-split は専用シールド（renode_usb_wired_split /
  renode_wired_split）前提で、CLine46 実機イメージはそのまま使えない。
  サブシステム一覧の確認自体は usb モードの実機イメージで足りるため、
  まずこちらを CI に載せる。有線分割で左右リレーまで見たい場合は、
  テスト用シールドに CLine46 のモジュール設定を載せた別ビルドが必要。
"""

from __future__ import annotations

import os
import random
import unittest
from pathlib import Path

import renode_harness

# 右手で有効なサブシステムのうち ID が確認できているもの。
# 診断系と settings-rpc は ID 未確認のため、総数と一覧表示で確認する。
EXPECTED_IDS = {
    "cormoran_ble",
    "zmk__settings",
    "cormoran_rip",
    "cormoran_custom_settings",
    "cormoran__runtime_macro",
    "cormoran__runtime_combo",
    "cormoran__os_detection",
    "simplelab__web_fw_updater",
}
# 右手 conf で有効なカスタムサブシステム総数（2026-12-26 時点）。
EXPECTED_MIN_COUNT = 13


def find_studio_proto_dir() -> Path:
    env = os.environ.get("ZMK_STUDIO_PROTO_DIR")
    if env:
        return Path(env)
    # west ワークスペース内の zmk-studio-messages を探す。
    for parent in Path(__file__).resolve().parents:
        for cand in parent.rglob("zmk-studio-messages/proto/zmk"):
            if cand.is_dir():
                return cand
    raise unittest.SkipTest(
        "zmk-studio-messages の proto が見つからない。"
        "ZMK_STUDIO_PROTO_DIR で proto/zmk ディレクトリを指定すること"
    )


class SubsystemListTest(unittest.TestCase):
    def test_list_custom_subsystems(self) -> None:
        mode = os.environ.get("ZMK_RENODE_MODE", "usb")
        if mode != "usb":
            self.skipTest(f"usb モード専用（現在: {mode}）")
        elf = Path(os.environ["ZMK_RENODE_ELF"])
        renode_path = os.environ.get("RENODE_PATH", "renode")
        studio_pb2 = renode_harness.load_studio_pb2(find_studio_proto_dir())
        self.assertIn(
            "custom",
            studio_pb2.Request.DESCRIPTOR.fields_by_name,
            "custom サブシステムの無い proto（上流イメージ）",
        )

        port_base = random.randint(26000, 40000)
        session, console, rpc = renode_harness.boot_single_real(
            renode_path,
            elf,
            port_base=port_base,
            repl_template="xiao_nrf52840_usb.repl",
            rtt=True,
        )
        cdc: list = []
        try:
            cdc, studio, _dual = renode_harness.wire_usb_studio_cdc(
                session, console, port_base, dut="CLine46_R"
            )
            req = studio_pb2.Request()
            req.request_id = 1
            req.custom.list_custom_subsystems.SetInParent()
            studio.send(req.SerializeToString())
            frame = studio.read_frame(timeout=30.0)
            self.assertIsNotNone(frame, "list_custom_subsystems 応答なし（タイムアウト）")
            resp = studio_pb2.Response()
            resp.ParseFromString(frame)
            self.assertEqual(resp.WhichOneof("type"), "request_response")
            self.assertEqual(resp.request_response.WhichOneof("subsystem"), "custom")
            subsystems = resp.request_response.custom.list_custom_subsystems.subsystems
            ids = [s.identifier for s in subsystems]
            print(f"サブシステム {len(ids)} 件: {ids}")
            self.assertGreaterEqual(
                len(ids),
                EXPECTED_MIN_COUNT,
                f"サブシステム数が想定より少ない: {ids}",
            )
            missing = EXPECTED_IDS - set(ids)
            self.assertFalse(missing, f"欠けているサブシステム: {missing}（一覧: {ids}）")
        finally:
            for sock in cdc:
                sock.close()
            rpc.close()
            console.close()
            session.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
