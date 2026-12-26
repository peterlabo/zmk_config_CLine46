#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""CLine46 Renode テスト共通ハーネス。

west zmk-renode-test が PYTHONPATH に載せる renode_harness の上に、
CLine46 固有の起動・Studio RPC クライアント・キー注入を載せる。

前提（テスト用ビルド）:
  tests/renode/renode-test.conf を EXTRA_CONF_FILE で足してビルドする。
  RTT ログ（キー位置・分割リンク状態の観測）と Studio ロック無効化
  （キーマップ等の secured RPC 読み取り）が目的で、実機用イメージとは
  別物。LTO 等の本番設定はそのまま含まれる。
"""

from __future__ import annotations

import importlib.util
import os
import random
import shutil
import re
import sys
import threading
import time
import unittest
from pathlib import Path

import renode_harness

# 右手で有効なサブシステムのうち ID が確認できているもの。
# 診断系（device-info / watchdog / kscan-diagnostics / input-stream /
# fast-keymap）と settings-rpc は ID 未確認のため総数で確認する。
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
EXPECTED_MIN_COUNT = 13

# CLine46 のキー数とレイヤー数（config/CLine46.keymap）。
EXPECTED_KEYS = 46
EXPECTED_MIN_LAYERS = 7

# チャーリープレックスの sense 側として保持するピン。
# gpios の 5 番目（xiao_d 6 = P1.11）。この列に割り当てられたキーは
# 左手では親指キー（Space レイヤー・クリック等）、右手では RGUI / RALT
# のみで、ブートローダーキー等は含まれない。
KEY_INJECT_PORT = "gpio1"
KEY_INJECT_PIN = 11
POSITION_RE = re.compile(r"position: (\d+)")


_renode_path_cache: str | None = None


def renode_path() -> str:
    """Renode 実行ファイルの解決は上流ハーネスへ委譲する。

    CI コンテナには renode が入っていないため、PATH 前提だと起動できない。
    上流 find_or_install_renode（1.16.1、USB モデルが 1.17.0 で
    コンパイルできないため固定）が未導入なら自動導入する。
    RENODE_BIN / RENODE_PATH で明示指定も可。
    """
    global _renode_path_cache
    if _renode_path_cache:
        return _renode_path_cache
    explicit = os.environ.get("RENODE_BIN") or os.environ.get("RENODE_PATH")
    if explicit:
        _renode_path_cache = explicit
        return explicit
    finder = getattr(renode_harness, "find_or_install_renode", None)
    found = (
        finder(version=os.environ.get("RENODE_VERSION", "1.16.1"))
        if finder is not None
        else shutil.which("renode")
    )
    if not found:
        raise AssertionError(
            "Renode が見つからず自動導入もできなかった。"
            "RENODE_BIN で実行ファイルを指定すること"
        )
    _renode_path_cache = str(found)
    return _renode_path_cache


# proto 探索は west ワークスペース内の既知モジュール配下だけを、
# 深さ上限付きで歩く。リポジトリ親方向への rglob は CI の
# ワークスペース全体（zephyr 等）を舐めて遅く、誤検出も招く。
_SKIP_DIRS = {".git", "build", "node_modules", "__pycache__"}


def _bounded_find(root: Path, filename: str, max_depth: int = 6) -> list[Path]:
    hits: list[Path] = []
    if not root.is_dir():
        return hits
    stack = [(root, 0)]
    while stack:
        cur, depth = stack.pop()
        try:
            entries = sorted(cur.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name not in _SKIP_DIRS and depth < max_depth:
                    stack.append((entry, depth + 1))
            elif entry.name == filename:
                hits.append(entry)
    return sorted(hits, key=lambda p: len(p.parts))


def _workspace_roots() -> list[Path]:
    roots = [Path(__file__).resolve().parents[2], Path.cwd()]
    seen: list[Path] = []
    for root in roots:
        if root.is_dir() and root not in seen:
            seen.append(root)
    return seen


def find_studio_proto_dir() -> Path:
    env = os.environ.get("ZMK_STUDIO_PROTO_DIR")
    if env:
        return Path(env)
    for root in _workspace_roots():
        for cand in (
            root / "zmk-studio-messages/proto/zmk",
            root / "zmk/zmk-studio-messages/proto/zmk",
        ):
            if cand.is_dir():
                return cand
        # zmk 配下だけ深さ上限付きで探す（全体 rglob はしない）。
        for hit in _bounded_find(root / "zmk", "core.proto"):
            if hit.parent.name == "zmk" and "zmk-studio-messages" in hit.parts:
                return hit.parent
    raise AssertionError(
        "zmk-studio-messages の proto が見つからない。"
        "ZMK_STUDIO_PROTO_DIR で proto/zmk ディレクトリを指定すること"
    )


def load_studio_pb2():
    pb2 = renode_harness.load_studio_pb2(find_studio_proto_dir())
    if "custom" not in pb2.Request.DESCRIPTOR.fields_by_name:
        raise AssertionError("custom サブシステムの無い proto（上流イメージ）")
    return pb2


# カスタムサブシステムの proto ファイル名 -> 読み込むモジュール名。
# west ワークスペース内の各モジュールリポジトリから探す。
CUSTOM_PROTOS = {
    "runtime_macro": "runtime_macro.proto",
    "runtime_combo": "runtime_combo.proto",
    "rip": "custom.proto",
    "ble_management": "ble_management.proto",
    "os_detection": "os_detection.proto",
}
# west.yml のプロジェクト名（ワークスペース直下のディレクトリ名）。
CUSTOM_PROTO_MODULES = {
    "runtime_macro": "zmk-feature-runtime-macro",
    "runtime_combo": "zmk-feature-runtime-combo",
    "rip": "zmk-module-runtime-input-processor",
    "ble_management": "zmk-module-ble-management",
    "os_detection": "zmk-feature-os-detection",
}


def load_custom_proto(name: str):
    """モジュール同梱の .proto を protoc で変換して読み込む。"""
    filename = CUSTOM_PROTOS[name]
    module_dir = CUSTOM_PROTO_MODULES[name]
    candidates: list[Path] = []
    for root in _workspace_roots():
        # 既知モジュール配下だけを深さ上限付きで探す。
        candidates.extend(_bounded_find(root / module_dir, filename))
        if candidates:
            break
    if not candidates:
        raise AssertionError(
            f"{filename} が {module_dir} 内に見つからない"
            "（west update 済みのワークスペースで実行すること）"
        )
    proto = sorted(candidates, key=lambda p: len(p.parts))[0]
    out_dir = renode_harness.compile_protos([proto], include_dirs=[proto.parent])
    generated = sorted(out_dir.rglob("*_pb2.py"))
    if not generated:
        raise AssertionError(f"{proto} の protoc 変換結果が無い")
    module_name = f"cline46_{name}_pb2"
    spec = importlib.util.spec_from_file_location(module_name, generated[0])
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class DrainThread(threading.Thread):
    """ソケットを読み続け、テキストを溜める（背圧による停止防止）。"""

    def __init__(self, sock) -> None:
        super().__init__(daemon=True)
        self._sock = sock
        self.text = ""
        self._lock = threading.Lock()

    def run(self) -> None:
        while True:
            try:
                chunk = renode_harness.drain_text(self._sock, timeout=0.5)
            except OSError:
                return
            if chunk:
                with self._lock:
                    self.text = (self.text + chunk)[-1_000_000:]

    def snapshot(self) -> str:
        with self._lock:
            return self.text

    def mark(self) -> int:
        """現在の末尾位置。注入前のログを誤検出しないための基準。"""
        return len(self.snapshot())

    def wait_for(
        self, pattern: re.Pattern, timeout: float, offset: int = 0
    ) -> re.Match | None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            text = self.snapshot()
            # 末尾保持で切り捨てられた場合は先頭から探す。
            match = pattern.search(text[offset:] if offset <= len(text) else text)
            if match:
                return match
            time.sleep(0.2)
        text = self.snapshot()
        return pattern.search(text[offset:] if offset <= len(text) else text)


class StudioClient:
    """Studio RPC の要求/応答を request_id で対応付ける最小クライアント。"""

    def __init__(self, sock, studio_pb2) -> None:
        self._sock = sock
        self._pb2 = studio_pb2
        self._next_id = 1
        self.notifications: list = []
        self.subsystems: list = []

    def call(self, build, timeout: float = 30.0):
        req = self._pb2.Request()
        req.request_id = self._next_id
        self._next_id += 1
        build(req)
        self._sock.send(req.SerializeToString())
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            frame = self._sock.read_frame(timeout=max(0.1, deadline - time.monotonic()))
            if frame is None:
                break
            resp = self._pb2.Response()
            resp.ParseFromString(frame)
            kind = resp.WhichOneof("type")
            if kind == "notification":
                self.notifications.append(resp.notification)
                continue
            if kind == "request_response" and (
                resp.request_response.request_id == req.request_id
            ):
                return resp.request_response
        raise AssertionError(f"Studio RPC 応答なし（request_id={req.request_id}）")

    def core(self, field: str):
        resp = self.call(lambda r: setattr(r.core, field, True))
        assert resp.WhichOneof("subsystem") == "core", resp
        return getattr(resp.core, field)

    def list_subsystems(self) -> list:
        resp = self.call(lambda r: r.custom.list_custom_subsystems.SetInParent())
        assert resp.WhichOneof("subsystem") == "custom", resp
        self.subsystems = list(resp.custom.list_custom_subsystems.subsystems)
        return self.subsystems

    def subsystem_index(self, identifier: str) -> int:
        if not self.subsystems:
            self.list_subsystems()
        for sub in self.subsystems:
            if sub.identifier == identifier:
                return sub.index
        raise AssertionError(
            f"サブシステム {identifier} が無い"
            f"（一覧: {[s.identifier for s in self.subsystems]}）"
        )

    def custom_call(self, identifier: str, payload: bytes, timeout: float = 30.0) -> bytes:
        index = self.subsystem_index(identifier)

        def build(req) -> None:
            req.custom.call.subsystem_index = index
            req.custom.call.payload = payload

        resp = self.call(build, timeout=timeout)
        assert resp.WhichOneof("subsystem") == "custom", resp
        return resp.custom.call.payload

    def custom_proto_call(self, identifier: str, module, request):
        payload = self.custom_call(identifier, request.SerializeToString())
        response = module.Response()
        response.ParseFromString(payload)
        if response.WhichOneof("response_type") == "error":
            raise AssertionError(f"{identifier} エラー: {response.error.message}")
        return response


def _close_quietly(sock) -> None:
    if sock is None:
        return
    try:
        sock.close()
    except Exception:
        pass


def _stop_quietly(session) -> None:
    try:
        session.stop()
    except Exception:
        pass


class UsbSession:
    """右手単体（USB CDC で Studio RPC）の起動と後片付け。"""

    def __init__(self, elf: Path) -> None:
        self.port_base = random.randint(26000, 40000)
        self.session = None
        self.console = None
        self.rpc = None
        self.cdc: list = []
        self.rtt = None
        self.console_drain = None
        self.client = None
        try:
            self.session, self.console, self.rpc = renode_harness.boot_single_real(
                renode_path(),
                elf,
                port_base=self.port_base,
                repl_template="xiao_nrf52840_usb.repl",
                rtt=True,
            )
            self.rtt = (
                DrainThread(self.session.rtt_socket._sock)
                if self.session.rtt_socket is not None
                else None
            )
            if self.rtt:
                self.rtt.start()
            self.console_drain = DrainThread(self.console._sock)
            self.console_drain.start()
            self.cdc, studio, _dual = renode_harness.wire_usb_studio_cdc(
                self.session, self.console, self.port_base, dut="CLine46_R"
            )
            self.client = StudioClient(studio, load_studio_pb2())
        except BaseException:
            # 生成途中の失敗で Renode プロセス・ソケットを残さない。
            self.close()
            raise

    def close(self) -> None:
        for sock in list(self.cdc):
            _close_quietly(sock)
        self.cdc = []
        _close_quietly(self.rpc)
        _close_quietly(self.console)
        if self.session is not None:
            if getattr(self.session, "rtt_socket", None) is not None:
                _close_quietly(self.session.rtt_socket)
            _stop_quietly(self.session)
            self.session = None


class SplitSession:
    """左右 BLE 分割（Studio は中央の USB CDC）の起動と後片付け。"""

    def __init__(self, central_elf: Path, peripheral_elf: Path) -> None:
        self.port_base = random.randint(26000, 40000)
        self.session = None
        self.central_console = None
        self.peripheral_console = None
        self.cdc: list = []
        self.central_rtt = None
        self.peripheral_rtt = None
        self.client = None
        try:
            (
                self.session,
                self.central_console,
                self.peripheral_console,
            ) = renode_harness.boot_usb_ble_split(
                renode_path(),
                central_elf=central_elf,
                peripheral_elf=peripheral_elf,
                port_base=self.port_base,
            )
            self.central_rtt = DrainThread(self.session.central_rtt._sock)
            self.peripheral_rtt = DrainThread(self.session.peripheral_rtt._sock)
            self.central_rtt.start()
            self.peripheral_rtt.start()
            for console in (self.central_console, self.peripheral_console):
                DrainThread(console._sock).start()
            # USB 列挙を先に済ませる。列挙前は中央が USB 初期化で止まり、
            # 分割ペアリングも進まない（ハーネスのスモークと同じ順序）。
            time.sleep(8.0)
            self.cdc = list(
                renode_harness.attach_dual_cdc_bridge(
                    self.session,
                    self.port_base + 4,
                    self.port_base + 5,
                    machines=("central", "peripheral"),
                )
            )
            mon = self.session.mon
            deadline = time.monotonic() + 30.0
            while time.monotonic() < deadline:
                if renode_harness.mon_flag(mon, "sysbus.bridge_cdc0 IsWired"):
                    break
                time.sleep(0.5)
            else:
                raise AssertionError("USB 列挙で CDC が配線されなかった")
            dual_cdc = bool(renode_harness.mon_flag(mon, "sysbus.bridge_cdc1 IsWired"))
            time.sleep(2.0)
            studio = self.cdc[1] if dual_cdc else self.cdc[0]
            self.client = StudioClient(studio, load_studio_pb2())
        except BaseException:
            self.close()
            raise

    def wait_split_link(self, timeout: float = 180.0) -> None:
        pattern = re.compile(r"Security changed.*level 2", re.DOTALL)
        if not self.peripheral_rtt.wait_for(pattern, timeout):
            tail = "\n".join(self.peripheral_rtt.snapshot().splitlines()[-25:])
            raise AssertionError(f"分割リンクが L2 にならなかった。末尾:\n{tail}")

    def close(self) -> None:
        for sock in list(self.cdc):
            _close_quietly(sock)
        self.cdc = []
        _close_quietly(self.central_console)
        _close_quietly(self.peripheral_console)
        if self.session is not None:
            _close_quietly(getattr(self.session, "central_rtt", None))
            _close_quietly(getattr(self.session, "peripheral_rtt", None))
            _stop_quietly(self.session)
            self.session = None


def inject_key(session, machine: str | None = None, hold: float = 1.0) -> None:
    """チャーリープレックスの 1 ピンを保持してキー入力を発生させる。"""
    assert session.mon is not None
    if machine is not None:
        session.mon.execute(f'mach set "{machine}"')
    session.mon.execute(f"sysbus.{KEY_INJECT_PORT} OnGPIO {KEY_INJECT_PIN} true")
    time.sleep(hold)
    session.mon.execute(f"sysbus.{KEY_INJECT_PORT} OnGPIO {KEY_INJECT_PIN} false")


def wait_key_position(
    session, rtt: DrainThread, machine: str | None, timeout: float = 60.0
) -> int:
    """キー注入を繰り返し、RTT の position ログを待つ。"""
    # 注入前に既にある position ログで成功扱いしない。
    offset = rtt.mark()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        inject_key(session, machine=machine)
        match = rtt.wait_for(POSITION_RE, timeout=3.0, offset=offset)
        if match:
            return int(match.group(1))
    tail = "\n".join(rtt.snapshot().splitlines()[-25:])
    raise AssertionError(f"キー入力が処理されなかった。RTT 末尾:\n{tail}")
