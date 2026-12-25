# 仮想テスト整備

実機なしで「LTO で機能が消えていないか」「Studio RPC が応答するか」を
確認するための仕組み。2026-12-26 整備。

## 1. ELF シンボル／文字列確認

`scripts/check_elf_symbols.py`

- 必須文字列（確認済みサブシステム ID 7 件、平滑化プロセッサ 3 件）が
  ELF / UF2 内に残っているか確認。欠ければ exit 1。
- ELF では nm / readelf のシンボルも表示（LTO の改名があり得るため警告止まり）。
- 診断系と settings-rpc は ID 未確認のため、検出候補の報告のみ。
  ID が判明したら `RIGHT_REQUIRED_STRINGS` に追加する。

現行 CI（`build-user-config.yml` 再利用）への追加可否:

- 再利用ワークフローは UF2 しか artifact に出さず、ELF は取れない。
- ただし文字列確認は UF2 でも可能（ペイロードに文字列が残る）。
  既存 artifact の UF2 に対してスクリプトを回すジョブなら追加できる。
- シンボルまで見たい場合は、別ジョブで自前ビルドが必要。
  `docs/virtual-test-workflow.yml` はその形（ビルド＋確認＋Renode）。

## 2. Renode サブシステム一覧取得

`tests/renode/subsystem_list_test.py`

- cormoran `zmk-west-commands` の `west zmk-renode-test` を使う。
- usb モードで右手実機イメージ（studio-rpc-usb-uart）を起動し、
  スモーク（起動・キー入力・GetDeviceInfo）の後に
  `list_custom_subsystems` で一覧を取得、件数 13 以上と既知 ID の
  存在を確認する。アンロック不要。
- 有線分割（wired-split）は専用シールド前提で CLine46 実機イメージを
  そのまま使えないため、まず usb モードを載せる。左右リレーまで
  見たい場合はテスト用シールド＋モジュール設定の別ビルドが要る。

前提:

- `config/west.yml` に `zmk-west-commands`（import: true）を追加。
  west コマンド提供のみで、ファームウェアには入らない。
- CI では `cormoran/zmk-west-commands/.github/actions/zmk-renode-test@main`
  が Renode と protobuf/protoc を用意する。
- ローカル実行には west ワークスペースと Renode が必要（この VM には未導入）。

## 適用手順（未実施）

1. `config/west.yml` に zmk-west-commands を追加してプッシュ。
2. `docs/virtual-test-workflow.yml` をブラウザ経由で
   `.github/workflows/virtual-test.yml` として配置。
   artifact 名（build ディレクトリ名）は初回実行ログで確認して合わせる。
3. CI が緑になることを確認。赤ければログの原文で切り分ける。

## できないこと

- PMW3610 の感度・揺れ、ジェスチャー認識感度
- 自己更新の QSPI 書き込み実挙動
- BLE 実環境の MTU、beacio 経由の書き込み
- 電池・LED・電源管理の実測

これらは実機確認が本命のまま。
