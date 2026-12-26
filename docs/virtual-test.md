# 仮想テスト

実機なしで確認できる範囲を全て含める。2026-12-26 整備・拡張。
関係ファイルの push / PR で CI 実行され（concurrency で古い実行は取消）、失敗すると Actions が赤くなる。
ファームウェアのビルドと公開は別ワークフローで止まらない。

## 確認範囲

| 対象 | 方法 |
|---|---|
| キーマップ整合 | `scripts/check_keymap.py`（全レイヤー 46 バインド、物理レイアウト、変換表、Esc コンボ、studio_unlock） |
| LTO で機能が消えていないか | `scripts/check_elf_symbols.py`（サブシステム ID と平滑化プロセッサの文字列・シンボル） |
| 起動・デバイス情報・ロック状態 | Renode 右手単体、USB CDC で Studio RPC |
| サブシステム一覧 | 同上。13 件以上と既知 ID 8 件 |
| キーマップ読み取り | 同上。7 レイヤー以上、全て 46 バインド |
| 物理レイアウト | 同上。46 キー |
| behavior 一覧と詳細 | 同上 |
| マクロ一覧 | 同上。件数と最大サイズ |
| コンボ一覧 | 同上。Esc（位置 0 1、有効）のデフォルト |
| スクロール等の入力プロセッサ設定 | 同上。2 件以上、1/8 倍・両軸反転のスクロール用を含む |
| 接続情報 | 同上。BLE プロファイル、出力優先、分割情報、OS 判定状態 |
| キー入力イベント | 同上。チャーリープレックスの 1 ピンを保持し、RTT の position ログを確認 |
| 左右リレー | Renode 左右 BLE 分割。暗号化リンク確立、分割情報で左手接続済み、左手キー入力が中央で処理されること |

書き込み系（キーマップ変更、マクロ作成、設定変更、ペアリング解除、
ファームウェア更新開始）は行わない。読み取りとキー入力のみ。

診断系（device-info / watchdog / kscan-diagnostics / input-stream /
fast-keymap）と Web 更新は proto が手元に無いため、サブシステム一覧への
存在確認まで。Custom Settings の一覧は通知ストリーム形式のため対象外。

## 構成

- `tests/renode/cline46_harness.py` 共通ハーネス（起動、Studio RPC
  クライアント、カスタム proto 読み込み、キー注入）
- `tests/renode/studio_rpc_test.py` 右手単体の全読み取り
- `tests/renode/split_relay_test.py` 左右 BLE 分割リレー（最大 2 回試行）
- `tests/renode/subsystem_list_test.py` 一覧だけの最小ケース
- `tests/renode/renode-test.conf` テスト用ビルドの追加設定
- `scripts/check_keymap.py` / `scripts/check_elf_symbols.py` 静的確認
- `docs/virtual-test-workflow.yml` ワークフロー案

## テスト用ビルド

実機用イメージそのままでは、secured RPC の読み取りにアンロックが要り、
キー位置ログも出ない。`renode-test.conf` を `EXTRA_CONF_FILE` で足す。

- RTT ログ（キー位置・分割リンク状態の観測）
- Studio ロック無効（実機のアンロックキーに相当）
- DLE 上限 27（Renode の無線モデルが 31 バイト超の PDU を切り捨てる）

LTO 等の本番設定はそのまま含まれる。テスト用イメージは焼かない。

ハーネスのスモークは使わない（`--skip-smoke`）。キー入力スモークが
kscan-gpio-direct の position 0 前提で、チャーリープレックスの
CLine46 には合わないため。起動・接続・キー入力・RPC は自前テストで見る。

キー注入は gpios 5 番目（xiao_d 6 = P1.11）を保持する。この列のキーは
左手では親指キー、右手では RGUI / RALT のみで、ブートローダーキーは
含まれない。

## BabbleSim について

左右リレーは Renode の BLE 分割で確認する。実機イメージそのままを
起動でき、テスト用キーマップやスナップショットの用意が要らない。
BabbleSim は nrf52_bsim 用の別キーマップ・設定と、出力スナップショットの
CI での合わせ込みが必要なため、現時点では入れていない。
暗号は Renode の fake CCM（恒等変換）で、暗号強度の確認にはならない。

## 適用手順

1. `config/west.yml` への zmk-west-commands 追加（適用済み）。
2. `docs/virtual-test-workflow.yml` をブラウザ経由で
   `.github/workflows/virtual-test.yml` として配置・更新。
3. CI が緑になることを確認。赤ければ失敗時 artifact（ログ・.config・ELF）と
   ログ原文で切り分ける。proto が見つからない等の環境不備は Skip ではなく
   失敗になる。実行証跡（サブシステム一覧・分割リンク確立の出力）が
   無い場合も失敗になる。
4. 実配置ワークフローが nice_nano_v2 / cline46_left / renode.conf 等の
   実機と異なる指定になっている場合は、本案で置き換える。実機は
   xiao_ble//zmk、CLine46_L / CLine46_R、config/CLine46.keymap、
   tests/renode/renode-test.conf。

## できないこと

- PMW3610 の感度・揺れ、ジェスチャー認識感度
- 自己更新の QSPI 書き込み実挙動
- BLE 実環境の MTU、接続間隔、beacio 経由の書き込み
- 電池・LED・電源管理の実測
- HID レポートの実出力（キー処理のログまで）

これらは実機確認が本命のまま。
