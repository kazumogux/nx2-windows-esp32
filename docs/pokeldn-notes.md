# pokeldn 先行事例メモ（2026-12-06 確認）

コードのコピーはせず、公開情報（README・docs）から構成と
再利用可能性、ライセンス上の注意をまとめたもの。

## 概要

- リポジトリ: https://github.com/easyworld/pokeldn
  （簡体中文ローカライズ fork。本家系譜は
  tornadus/frlg-ldn-trade → MercuryEnigma/frlg-ldn-trade → pokeldn）
- サイト: https://pokeldn.app/
- 内容: ESP32 ボードを USB 接続し、実機 Switch / Switch 2 の
  ポケモン各作品と LDN/Pia ローカル通信（交換・対戦等）を行う。
  本体側インストール不要。ホストにも参加側にもなれる。
- デスクトップアプリは Windows / macOS / Linux 対応。
  Android / iOS 版もあり（iOS は Bluetooth 経由）。
- 利用者に求めるのは対応 ESP32 ボード、USB データケーブル、
  自分の prod.keys、対象ゲームのみ。
- ライセンス: **AGPL-3.0**（README に明記。商標等の権利は付与されない旨、
  商用・宣伝利用を推奨しない旨の注記あり）

## リポジトリ構成（ルート）

- `firmware/` — ESP32 無線ファームウェア
- `pokeldn/` — ホスト側 Python パッケージ（LDN ライブラリ含む）
- `gui/` — デスクトップアプリ
- `docs/` — プロトコル解析・ハードウェア文書
  （`docs/hardware_esp32.md` が無線まわりの詳細）
- `tools/`、`scripts/`、`tests/`、`vendor/`、`examples/`、`config/` 等

## アーキテクチャ（本プロジェクトが学ぶべき点）

- **ESP32 は無線機に徹する**: LDN アクションフレームと Ethernet
  フレームを運び、advertisement の暗号処理・LDN 認証・IP・Pia は
  ホスト（PC）側。ホストに Wi-Fi ドライバは不要。
- 役割は 3 つ:
  - idle: 1 チャンネルで promiscuous 受信し、Nintendo LDN プレフィックス
    （`7f 00 22 aa`）の action frame をホストへ転送
  - station: ホストが導出した CCMP 鍵で本体のネットワークに参加
  - access point: 隠蔽 SSID の WPA2 ネットワークをホスト指定 BSSID で立て、
    同じ鍵で待ち受ける（← 本プロジェクトに必要なホスト役）
- **静的 CCMP 鍵の解法**: 本体ネットワークに 4-way handshake はなく、
  両端が advertisement の server random から CCMP 鍵を導出する。
  ファームウェアは ESP-IDF 非公開の `struct wpa_funcs` テーブルの
  4 エントリを差し替え、内部 API
  （`esp_wifi_set_ap_key_internal` 等）で鍵をインストールする。
  レイアウトは ESP-IDF v6.1 blob の ABI で、他バージョンでは
  ビルドを拒否する作り。**ESP-IDF バージョン固定が前提**。
- シリアルプロトコル: COBS フレーム＋CRC32。AP_START / ETH_TX /
  RAW_TX（advertisement 用生送信）等のコマンド体系。
- USB 実測: S3/C3/C6 で約 824〜883 KB/s（2MB BENCH、欠落なし）。
  771MB 転送で約 15 分級という見積もりの根拠。
- 対応チップ: 無印 ESP32 / S2 以外（S3・C3・C6）。全て 2.4GHz。
  S3 はネイティブ USB Serial/JTAG（GPIO19/20）を使う。
  UART ブリッジ側ソケットへ書き込むと書き込み自体は成功しても
  無線ファームウェアが応答しない、という注意が明記されている。
  かずまの Freenove ボードでもソケット確認が重要。
- SoftAP beacon の差異表が docs にある（隠蔽 SSID 要素長、
  Rates 順序、capability、HT/WMM 要素、RSN 要素は差し替え可等）。
  blob の beacon は止められず、`esp_wifi_80211_tx` は beacon を
  受け付けるが association response は拒否する、等の制約も明記。

## 再利用可能な部分と注意

| 部分 | 再利用価値 | 注意 |
|---|---|---|
| ESP32 無線ファームウェア（AP 役・静的鍵） | 最大。ここが本プロジェクトの技術的核 | AGPL-3.0。流用・改変して配布する場合はソース公開義務等が発生。ESP-IDF v6.1 固定 |
| Windows アプリのボード書き込み機能 | 配布形態の前例として有用（Board ページから書き込み、チップ判定、誤ソケット検出） | 同上。esptool 利用部分は GPLv2+ の確認も必要 |
| LDN 認証・広告暗号ロジック（ホスト側） | プロトコル理解と実装の参考 | 同上。kinnay の LDN ライブラリ／NintendoClients Wiki が基盤 |
| プロトコル文書（docs） | 読解資料として有用 | 文書の転載はせず、出典リンクで参照する |

## ライセンス上の注意（要約）

- pokeldn のコードを流用・改変して配布する場合、AGPL-3.0 の条件
  （ソース公開、同一ライセンスでの配布、ネットワーク越し利用時の
  ソース提供等）に従う必要がある。
- NX2 系（GPL-2.0 表記、only/or-later 未確定）と組み合わせる場合の
  互換性は [open-questions.md](open-questions.md) の整理事項。
- 実験段階（個人利用・非配布）では問題にならないが、
  どの部分を流用したかは最初から記録しておくこと。
- なお pokeldn には Windows USB Wi-Fi アダプタ用デーモン（ldnrs）を
  使う任意の無線バックエンドも存在する（README の Credits・
  ドキュメント目次に記載）。ESP32 方式が本命だが、将来の比較対象として記録。
