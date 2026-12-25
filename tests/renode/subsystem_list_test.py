#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""サブシステム一覧だけの最小確認（LTO で登録が消えていないか）。

全範囲の確認は studio_rpc_test.py と split_relay_test.py が担う。
こちらは単独でも回せる最小ケースとして残す。
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

import cline46_harness as ch


class SubsystemListTest(unittest.TestCase):
    def test_list_custom_subsystems(self) -> None:
        if os.environ.get("ZMK_RENODE_SPLIT_LINK", "none") != "none":
            self.skipTest("右手単体専用")
        usb = ch.UsbSession(Path(os.environ["ZMK_RENODE_ELF"]))
        try:
            subsystems = usb.client.list_subsystems()
            ids = [s.identifier for s in subsystems]
            print(f"サブシステム {len(ids)} 件: {ids}")
            self.assertGreaterEqual(len(ids), ch.EXPECTED_MIN_COUNT)
            self.assertFalse(ch.EXPECTED_IDS - set(ids))
        finally:
            usb.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
