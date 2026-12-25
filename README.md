# zmk-config-CLine46

[takamaru-fpv/zmk_config_CLine46](https://github.com/takamaru-fpv/zmk_config_CLine46) の fork。
[DYA Studio](https://github.com/cormoran/dya-studio) でマクロ／コンボとスクロール設定を
実行時に編集できる版。ハードウェア構成は元のまま。

## 元からの変更点

- ZMK 基盤を [cormoran/zmk](https://github.com/cormoran/zmk) fork `v0.3-branch+dya` から
  `main+dya` へ更新（Runtime Macro/Combo モジュールの前提）
  - ボード名 `seeeduino_xiao_ble` → `xiao_ble//zmk`
  - [badjeff/zmk-pmw3610-driver](https://github.com/badjeff/zmk-pmw3610-driver) を `main` 版へ
    （compatible `pixart,pmw3610-alt`、Kconfig 接頭辞 `CONFIG_PMW3610_ALT_`）
  - [caksoylar/zmk-rgbled-widget](https://github.com/caksoylar/zmk-rgbled-widget)、
    [cormoran/zmk-module-ble-management](https://github.com/cormoran/zmk-module-ble-management)、
    [cormoran/zmk-module-settings-rpc](https://github.com/cormoran/zmk-module-settings-rpc)、
    [cormoran/zmk-module-runtime-input-processor](https://github.com/cormoran/zmk-module-runtime-input-processor)
    を `main` 版へ
  - 無効化されていた Battery History モジュールを削除
  - 電池管理は
    [takamaru-fpv/zmk-feature-non-lipo-battery-management](https://github.com/takamaru-fpv/zmk-feature-non-lipo-battery-management)
    のまま
- Runtime Macro / Runtime Combo / Custom Settings を追加
  （[cormoran/zmk-feature-runtime-macro](https://github.com/cormoran/zmk-feature-runtime-macro)、
  [cormoran/zmk-feature-runtime-combo](https://github.com/cormoran/zmk-feature-runtime-combo)、
  [cormoran/zmk-feature-custom-settings](https://github.com/cormoran/zmk-feature-custom-settings)）
  - コンボは左上2キー（Tab+Q）で Esc のみ。Runtime Combo のコンパイル時デフォルトとして定義
  - マクロは DYA Studio で作成し、割り当てられたスロット番号を
    キーマップ編集で `&rmacro <スロット>` として割り当て
- スクロール設定を scroll 用 Runtime Input Processor に集約
  - 初期値は従来の固定チェーン（両軸反転、1/8 倍）と同等
- トラックボール低速時の揺れ対策にデッドゾーンと平滑化を追加（自前入力プロセッサ、MIT）
  - カーソル、ジェスチャー、スクロールの各チェーンに適用
- トラックボールジェスチャーを追加
  （[kot149/zmk-mouse-gesture](https://github.com/kot149/zmk-mouse-gesture)）
  - 中クリック長押し（レイヤー2）で起動。タップは中クリックのまま
  - 右転がしで次のアプリ、左転がしで前のアプリ
  - 上転がしで Mission Control／タスクビュー、下転がしで App Exposé／デスクトップ表示
  - 下→右でタブを閉じる、下→左で新規タブ
- OS 自動判定を追加
  （[cormoran/zmk-feature-os-detection](https://github.com/cormoran/zmk-feature-os-detection)）
  - Windows 接続時のみジェスチャーとスクリーンショット／ロックを Windows 用へ切り替え
  - 判定が外れる場合は DYA Studio の Connection 画面でプロファイルごとに固定
- 診断系と Fast Keymap を両手に追加
  （[cormoran/zmk-feature-device-info](https://github.com/cormoran/zmk-feature-device-info)、
  [cormoran/zmk-feature-watchdog](https://github.com/cormoran/zmk-feature-watchdog)、
  [cormoran/zmk-feature-kscan-diagnostics](https://github.com/cormoran/zmk-feature-kscan-diagnostics)、
  [cormoran/zmk-feature-input-stream](https://github.com/cormoran/zmk-feature-input-stream)、
  [cormoran/zmk-feature-fast-keymap](https://github.com/cormoran/zmk-feature-fast-keymap)）
- Web ファームウェア更新を追加
  （[peterlabo/zmk-feature-web-firmware-updater](https://github.com/peterlabo/zmk-feature-web-firmware-updater)（[4mplelab版](https://github.com/4mplelab/zmk-feature-web-firmware-updater)のフォーク、MIT）、自己更新有効）
  - [管理画面](https://peterlabo.github.io/zmk_config_CLine46/) で
    キーマップ／マクロ／コンボ／スクロール／接続（BLEプロファイル・OS固定）／
    ファームウェア更新を編集。PC の Chrome／Edge は USB、
    iPhone Safari＋beacio は Bluetooth で接続
  - キーコード選択UIは未実装でパラメータは数値入力。物理レイアウト描画なし。
    実機未確認
  - 公開先は
    [GitHub Pages](https://peterlabo.github.io/zmk_config_CLine46/firmware.json)
- キーマップ変更
  - レイヤー0は現行配置、レイヤー1は数字／記号（下段左端にバッククォートとバックスラッシュ）
  - レイヤー2（中クリック長押し）：ロック、明るさ、スクリーンショット、メディア、
    矢印、Home／End／PageUp／PageDown
  - レイヤー3（スクロール／BT）：BT 切り替え、OUT_USB（BT4 の上）、
    ブートローダーキー（左右端の上から3番目、押した側に効く）
  - 内部用レイヤーを含め全7レイヤー
- 無操作1分でアイドル、無操作2時間でスリープ
- ビルド成果物を `firmware/日時/` フォルダへ自動格納

## 使い方

1. 初回は `firmware/` の最新フォルダ、または GitHub Actions のビルド成果物
   （左・右・settings_reset）を書き込む。以降の更新は更新ページから
   - 基盤更新で保存設定の互換が切れる場合があるため、必要に応じて
     settings_reset を書き込んでから再ペアリング
   - ブートローダーキーを使う場合は左側から書き込む
2. [DYA Studio](https://studio.dya.cormoran.works) に USB または BLE で接続
   - iPhone の場合は Safari 拡張
     [beacio](https://apps.apple.com/au/app/beacio/id6761301368) 経由で接続可能
3. マクロ／コンボの作成・編集には Studio アンロックが必要
   （レイヤー3の `&studio_unlock` キーを押す）
4. スクロール設定は Trackball 画面の scroll プロセッサで変更して保存

ジェスチャーと揺れ対策の設定はファームウェア側の固定値。
変更する場合は設定を編集して再ビルドする。

元に戻す場合は fork 元の公開ファームウェアを書き込む。

![CLine46 keymap](keymap-drawer/CLine46.svg)
