#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""右手単体で、できる範囲の Studio RPC 読み取りを全て確認する。

対象: 起動、デバイス情報、サブシステム一覧、キーマップ、物理レイアウト、
behavior 一覧、マクロ一覧、コンボ一覧（Esc デフォルト）、スクロール等の
入力プロセッサ設定、BLE プロファイル・出力優先・分割情報、OS 判定状態、
キー入力イベント。

書き込み系（キーマップ変更、マクロ作成、設定変更、更新開始）は行わない。
診断系と Web 更新は proto が手元に無いため、サブシステム一覧への
存在確認までとする。

実行は west zmk-renode-test 経由（host-link usb / split-link none）。
テスト用ビルド（tests/renode/renode-test.conf 追加）前提。
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

import cline46_harness as ch


class StudioRpcTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if os.environ.get("ZMK_RENODE_SPLIT_LINK", "none") != "none":
            raise unittest.SkipTest("右手単体専用（分割実行では split_relay_test が担う）")
        elf = Path(os.environ["ZMK_RENODE_ELF"])
        cls.usb = ch.UsbSession(elf)
        cls.client = cls.usb.client

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "usb"):
            cls.usb.close()

    def test_01_device_info(self) -> None:
        info = self.client.core("get_device_info")
        print(f"デバイス名: {info.name!r}")
        self.assertTrue(info.name)
        lock = self.client.core("get_lock_state")
        print(f"ロック状態: {lock}（テスト用ビルドはロック無効）")

    def test_02_subsystems(self) -> None:
        subsystems = self.client.list_subsystems()
        ids = [s.identifier for s in subsystems]
        print(f"サブシステム {len(ids)} 件: {ids}")
        self.assertGreaterEqual(len(ids), ch.EXPECTED_MIN_COUNT)
        self.assertFalse(ch.EXPECTED_IDS - set(ids))

    def test_03_keymap(self) -> None:
        resp = self.client.call(lambda r: setattr(r.keymap, "get_keymap", True))
        keymap = resp.keymap.get_keymap
        print(
            f"レイヤー {len(keymap.layers)} 件、"
            f"利用可能 {keymap.available_layers} 件"
        )
        self.assertGreaterEqual(len(keymap.layers), ch.EXPECTED_MIN_LAYERS)
        for layer in keymap.layers:
            self.assertEqual(
                len(layer.bindings),
                ch.EXPECTED_KEYS,
                f"レイヤー {layer.name!r} のバインド数",
            )

    def test_04_physical_layouts(self) -> None:
        resp = self.client.call(
            lambda r: setattr(r.keymap, "get_physical_layouts", True)
        )
        layouts = resp.keymap.get_physical_layouts.layouts
        self.assertGreaterEqual(len(layouts), 1)
        self.assertEqual(len(layouts[0].keys), ch.EXPECTED_KEYS)

    def test_05_behaviors(self) -> None:
        resp = self.client.call(
            lambda r: setattr(r.behaviors, "list_all_behaviors", True)
        )
        ids = list(resp.behaviors.list_all_behaviors.behaviors)
        print(f"behavior {len(ids)} 件")
        self.assertTrue(ids)
        for behavior_id in ids[:64]:
            detail_resp = self.client.call(
                lambda r, bid=behavior_id: setattr(
                    r.behaviors.get_behavior_details, "behavior_id", bid
                )
            )
            detail = detail_resp.behaviors.get_behavior_details
            self.assertTrue(detail.display_name, f"behavior {behavior_id}")

    def test_06_macro_list(self) -> None:
        module = ch.load_custom_proto("runtime_macro")
        request = module.Request()
        request.list_macros.SetInParent()
        response = self.client.custom_proto_call(
            "cormoran__runtime_macro", module, request
        )
        macros = response.list_macros
        print(
            f"マクロ {len(macros.macros)} 件、"
            f"最大 {macros.max_macro_bytes} バイト"
        )
        self.assertGreater(macros.max_macro_bytes, 0)

    def test_07_combo_list(self) -> None:
        module = ch.load_custom_proto("runtime_combo")
        request = module.Request()
        request.list_combos.SetInParent()
        response = self.client.custom_proto_call(
            "cormoran__runtime_combo", module, request
        )
        combos = list(response.list_combos.combos)
        print(f"コンボ {len(combos)} 件: {[(c.name, list(c.key_positions)) for c in combos]}")
        esc = [c for c in combos if c.name == "Esc"]
        self.assertTrue(esc, "Esc コンボのデフォルトが無い")
        self.assertEqual(list(esc[0].key_positions), [0, 1])
        self.assertTrue(esc[0].enabled)

    def test_08_input_processors(self) -> None:
        module = ch.load_custom_proto("rip")
        processors = []
        for processor_id in range(8):
            request = module.Request()
            request.get_input_processor.id = processor_id
            try:
                response = self.client.custom_proto_call(
                    "cormoran_rip", module, request
                )
            except AssertionError:
                continue
            if response.WhichOneof("response_type") == "get_input_processor":
                processors.append(response.get_input_processor.processor)
        for p in processors:
            print(
                f"入力プロセッサ {p.id} {p.name!r} "
                f"倍率 {p.scale_multiplier}/{p.scale_divisor} "
                f"x反転 {p.x_invert} y反転 {p.y_invert} "
                f"スクロール変換 {p.xy_to_scroll_enabled}"
            )
        # カーソル用とスクロール用の 2 件以上があること。
        self.assertGreaterEqual(len(processors), 2)
        scroll = [
            p
            for p in processors
            if p.scale_multiplier == 1 and p.scale_divisor == 8
        ]
        self.assertTrue(scroll, "1/8 倍のスクロール用プロセッサが無い")
        self.assertTrue(scroll[0].x_invert)
        self.assertTrue(scroll[0].y_invert)

    def test_09_ble_and_split_info(self) -> None:
        module = ch.load_custom_proto("ble_management")

        request = module.Request()
        request.get_profiles.SetInParent()
        response = self.client.custom_proto_call("cormoran_ble", module, request)
        profiles = list(response.get_profiles.profiles)
        print(f"BLE プロファイル {len(profiles)} 件")
        self.assertGreaterEqual(len(profiles), 1)

        request = module.Request()
        request.get_output_priority.SetInParent()
        response = self.client.custom_proto_call("cormoran_ble", module, request)
        self.assertIn(response.get_output_priority.priority, (0, 1))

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

    def test_10_os_detection(self) -> None:
        module = ch.load_custom_proto("os_detection")
        request = module.Request()
        request.get_state.SetInParent()
        response = self.client.custom_proto_call(
            "cormoran__os_detection", module, request
        )
        state = response.state
        print(
            f"OS 判定: 現在 {state.current_effective}、"
            f"BLE プロファイル {len(state.ble_profiles)} 件"
        )
        self.assertIn(state.current_effective, range(7))

    def test_99_key_input(self) -> None:
        self.assertIsNotNone(self.usb.rtt, "RTT が無い（テスト用ビルドか確認）")
        position = ch.wait_key_position(
            self.usb.session, self.usb.rtt, machine="single"
        )
        print(f"キー入力を処理: position {position}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
