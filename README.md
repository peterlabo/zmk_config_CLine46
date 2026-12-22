# zmk-config-CLine46

[takamaru-fpv/zmk_config_CLine46](https://github.com/takamaru-fpv/zmk_config_CLine46) の fork。
[DYA Studio](https://github.com/cormoran/dya-studio) でマクロ／コンボとスクロール設定を
実行時に編集できる版。ハードウェア構成は元のまま。

## 元からの変更点

- ZMK 基盤を cormoran fork `v0.3-branch+dya` から `main+dya` へ更新
  （Runtime Macro/Combo モジュールの前提）
  - ボード名 `seeeduino_xiao_ble` → `xiao_ble//zmk`
  - badjeff PMW3610 ドライバを `main` 版へ（compatible `pixart,pmw3610-alt`、
    Kconfig 接頭辞 `CONFIG_PMW3610_ALT_`）
  - rgbled-widget、BLE 管理、Settings RPC、Runtime Input Processor を `main` 版へ
  - 無効化されていた Battery History モジュールを削除
- Runtime Macro / Runtime Combo / Custom Settings を追加
  - コンボ（Tab、Shift+Tab、左上2キーでEsc）は Runtime Combo のコンパイル時デフォルトとして定義
  - マクロは DYA Studio で作成し、割り当てられたスロット番号を
    キーマップ編集で `&rmacro <スロット>` として割り当て
- スクロール設定を scroll 用 Runtime Input Processor に集約
  - 初期値は従来の固定チェーン（両軸反転、1/8 倍）と同等
- トラックボールに慣性を追加（amgskobo/zmk-input-inertia、弱め設定）
- トラックボールジェスチャーを追加（kot149/zmk-mouse-gesture）
  - 中クリック長押し（レイヤー2）で起動。タップは中クリックのまま
  - OS 自動判定で Windows 接続時のみ Windows 用ショートカットへ切り替え
    （判定が外れる場合は DYA Studio の Connection 画面でプロファイルごとに固定）
  - 右転がしで次のアプリ、左転がしで前のアプリ
  - 上転がしで Mission Control／タスクビュー、下転がしで App Exposé／デスクトップ表示
  - 下→右でタブを閉じる、下→左で新規タブ

## 使い方

1. GitHub Actions のビルド成果物（左・右・settings_reset）を書き込む
   - 基盤更新で保存設定の互換が切れる場合があるため、必要に応じて
     settings_reset を書き込んでから再ペアリング
2. [DYA Studio](https://studio.dya.cormoran.works) に USB または BLE で接続
3. マクロ／コンボの作成・編集には Studio アンロックが必要
   （レイヤー3の `&studio_unlock` キーを押す）
4. スクロール設定は Trackball 画面の scroll プロセッサで変更して保存

元に戻す場合は fork 元の公開ファームウェアを書き込む。
