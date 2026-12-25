#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""左右 BLE 分割のリレーを Renode で確認する。

中央（右手）は USB CDC で Studio RPC、左手とは BLE 分割リンク。
確認範囲: 暗号化分割リンク確立、デバイス情報、サブシステム一覧、
分割情報で左手接続済み、左手キー入力が中央へリレーされ処理されること。

BabbleSim ではなく Renode を使う理由: 実機イメージそのままを起動でき、
テスト用キーマップやスナップショットの用意が要らないため。
暗号は fake CCM（恒等変換）で、暗号強度の確認にはならない。

実行は west zmk-renode-test 経由（host-link usb / split-link ble）。
テスト用ビルド（tests/renode/renode-test.conf 追加）前提。
ペアリングは確率的に失敗し得るため、全体を最大 3 回試す。
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

import cline46_harness as ch


class SplitRelayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        peripheral = os.environ.get("ZMK_RENODE_PERIPHERAL_ELF")
        if not peripheral:
            raise unittest.SkipTest("分割実行専用（ZMK_RENODE_PERIPHERAL_ELF が無い）")
        central_elf = Path(os.environ["ZMK_RENODE_ELF"])
        peripheral_elf = Path(peripheral)
        last_error: Exception | None = None
        for attempt in range(1, 4):
            split = None
            try:
                split = ch.SplitSession(central_elf, peripheral_elf)
                split.wait_split_link()
                cls.split = split
                cls.client = split.client
                print(f"分割リンク確立（試行 {attempt}）")
                return
            except (AssertionError, TimeoutError, OSError) as error:
                last_error = error
                print(f"試行 {attempt} 失敗: {error!r}")
                if split is not None:
                    split.close()
        raise AssertionError(f"分割リンクが確立しなかった: {last_error!r}")

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "split"):
            cls.split.close()

    def test_01_device_info_and_subsystems(self) -> None:
        info = self.client.core("get_device_info")
        self.assertTrue(info.name)
        subsystems = self.client.list_subsystems()
        ids = [s.identifier for s in subsystems]
        print(f"サブシステム {len(ids)} 件: {ids}")
        self.assertGreaterEqual(len(ids), ch.EXPECTED_MIN_COUNT)
        self.assertFalse(ch.EXPECTED_IDS - set(ids))

    def test_02_split_info_connected(self) -> None:
        module = ch.load_custom_proto("ble_management")
        request = module.Request()
        request.get_split_info.SetInParent()
        response = self.client.custom_proto_call("cormoran_ble", module, request)
        info = response.get_split_info.info
        print(
            f"分割: is_split={info.is_split} is_central={info.is_central} "
            f"peripheral_connected={info.peripheral_connected}"
        )
        self.assertTrue(info.is_split)
        self.assertTrue(info.is_central)
        self.assertTrue(info.peripheral_connected)

    def test_03_peripheral_key_relay(self) -> None:
        position = ch.wait_key_position(
            self.split.session,
            self.split.central_rtt,
            machine="peripheral",
            timeout=120.0,
        )
        print(f"左手キー入力を中央で処理: position {position}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
