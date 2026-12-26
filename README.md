# zmk-config-CLine46

[takamaru-fpv/zmk_config_CLine46](https://github.com/takamaru-fpv/zmk_config_CLine46) の fork。
GUI での設定は行わず、キーマップと各種設定はファームウェア側で固定する版。
ハードウェア構成は元のまま。

## 元からの変更点

- ZMK 基盤は [zmkfirmware/zmk](https://github.com/zmkfirmware/zmk) `main`
  - ボード名 `seeeduino_xiao_ble` → `xiao_ble//zmk`
  - [badjeff/zmk-pmw3610-driver](https://github.com/badjeff/zmk-pmw3610-driver) を `main` 版へ
    （compatible `pixart,pmw3610-alt`、Kconfig 接頭辞 `CONFIG_PMW3610_ALT_`）
  - [caksoylar/zmk-rgbled-widget](https://github.com/caksoylar/zmk-rgbled-widget) を `main` 版へ
  - 無効化されていた Battery History モジュールを削除
  - 電池管理は
    [takamaru-fpv/zmk-feature-non-lipo-battery-management](https://github.com/takamaru-fpv/zmk-feature-non-lipo-battery-management)
    のまま
- コンボは左上2キー（Tab+Q）で Esc のみ。ZMK 標準コンボとして定義
- カーソル／スクロール倍率はファームウェア固定
  - カーソル75%（3/4倍）、スクロール10%（1/10倍、両軸反転）
- トラックボール低速時の揺れ対策にデッドゾーンと平滑化を追加（自前入力プロセッサ、MIT）
  - カーソル、ジェスチャー、スクロールの各チェーンに適用
- トラックボールに慣性を追加
  （[amgskobo/zmk-input-inertia](https://github.com/amgskobo/zmk-input-inertia)）
  - Magic Trackpad相当の減衰。Appleの時定数約500msに寄せ、
    カーソルは35msごとに速度93%保持、スクロールは50msごとに90%保持
  - カーソルとスクロールで同じノードを共有し、片方の手動入力で
    もう片方の慣性が止まる。ジェスチャー中は慣性なし
- トラックボールジェスチャーを追加
  （[kot149/zmk-mouse-gesture](https://github.com/kot149/zmk-mouse-gesture)）
  - 中クリック長押し（レイヤー2）で起動。タップは中クリックのまま
  - 右転がしで次のアプリ、左転がしで前のアプリ
  - 上転がしで Mission Control／タスクビュー、下転がしで App Exposé／デスクトップ表示
  - 下→右でタブを閉じる、下→左で新規タブ
- オートマウスレイヤーを追加
  - トラックボール移動で Mac はレイヤー4（gesture_mac）、
    Windows はレイヤー5（gesture_win）を自動有効化し、
    I/O/P 位置で左／中／右クリックできる。
    O 位置（中クリック）は長押しでスクロール（専用レイヤー9、離すと解除）。
    手動ジェスチャー用レイヤー7/8でも同じ。レイヤー3はBT／
    ブートローダーキーを持つためスクロール専用には流用しない
  - 移動停止から1000msで解除。キー入力から200ms以内の移動では
    有効化しない。クリック位置・修飾キー・親指マウスボタンでは解除しない
  - レイヤー4/5は条件付きレイヤーの対象にすると自動有効化できないため、
    手動ジェスチャー用レイヤーを7（Mac）／8（Windows）へ分離した。
    中クリック長押しのジェスチャーと Windows 用ロック／
    スクリーンショット上書きは従来どおり
- Windows用レイヤー（レイヤー6）はレイヤー3のトグルキーで手動切り替え
  - レイヤー6有効時は中クリック長押しのジェスチャーと
    スクリーンショット／ロックが Windows 用へ切り替わる（条件付きレイヤー）
  - レイヤー1〜5、7〜9はモーメンタリー／条件付き／自動有効化レイヤー
- キーマップ変更
  - レイヤー0は現行配置、レイヤー1は数字／記号（下段左端にバッククォートとバックスラッシュ）
  - レイヤー2（中クリック長押し）：ロック、明るさ、スクリーンショット、メディア、
    矢印、Home／End／PageUp／PageDown
  - レイヤー3（スクロール／BT）：BT 切り替え、OUT_USB（BT4 の上）、
    Windows用レイヤー切り替え（OUT_USB の右2キー目）、
    ブートローダーキー（左右端の上から3番目、押した側に効く）
  - 内部用レイヤーを含め全10レイヤー
- BLE の PHY 2M を無効化し 1M 固定（右手のみ）
  - 一部ホスト（Android TV 等）でペアリング候補に出ても接続できない
    問題への対策（[ZMK 公式の回避策](https://zmk.dev/docs/troubleshooting/connection-issues)）
  - 左右間リンクも 1M になる
- 無操作1分でアイドル、無操作2時間でスリープ
- ビルド成果物を `firmware/日時/` フォルダへ自動格納

## 使い方

1. `firmware/` の最新フォルダ、または GitHub Actions のビルド成果物
   （左・右・settings_reset）を書き込む
   - 基盤更新で保存設定の互換が切れる場合があるため、必要に応じて
     settings_reset を書き込んでから再ペアリング
   - ブートローダーキーを使う場合は左側から書き込む
2. キーマップ、コンボ、カーソル／スクロール倍率、ジェスチャー、揺れ対策は
   すべてファームウェア側の固定値。変更する場合は設定を編集して再ビルドする

元に戻す場合は fork 元の公開ファームウェアを書き込む。

![CLine46 keymap](keymap-drawer/CLine46.svg)
