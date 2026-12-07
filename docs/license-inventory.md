# ライセンス棚卸しと自作化の記録（2026-12-07）

公開配布に向け、PC_SERVER（NX2 Local Updater AIO 同梱）由来の
コードを自作実装へ置き換える作業の記録。かずまの指示は
「自作できるところは自作する方向で進めて」。

重要な前提:

- **既定経路は従来どおり**。利用者が用意した PC_SERVER フォルダを
  実行時に読み込む。2026-12-07 夜の exFAT 実機テストはこの
  既定経路で行う想定で、今回の変更で既定動作・CLI フラグ・
  ログ形式は変えていない。
- 自作実装は **opt-in**（`--builtin-ldn` / `--builtin-delivery` /
  両方まとめて `--builtin-protocol`）。単体テストは通っているが
  **実機未検証**。既定化は実機比較が済んでから判断する。
- PC_SERVER 本体は本リポジトリに同梱していないし、今回も
  コピーしていない。AIO の LICENSE は GPL Version 2 本文で、
  only / or-later は判定材料がないため、保守的に
  GPL-2.0-only 相当として扱う前提は変わらない。
- 本書は法的助言ではない。最終的な配布形態とライセンス表記は
  別途確定する（docs/release-checklist.md）。

## 棚卸し表

### host/nx2esp/

| コンポーネント | 由来判定 | 取った措置 |
|---|---|---|
| `proto.py` | 自作（USB CDC COBS+CRC32、firmware `proto.c` と対） | 変更なし |
| `esp32_client.py` | 自作（ESP32 制御クライアント） | 変更なし |
| `carriers.py` | 自作（公開タイトル一覧と成功報告の値。BotW/Civ7 バージョン未確認） | 変更なし |
| `virtual_socket.py` | 自作（ESP32 TCP 中継上の socket 互換シム） | 説明文を特定モジュール名に依存しない表現へ整理。インターフェース不変 |
| `radio_backend.py` | 本プロジェクト実装。ただし LDN 認証の流れは観測済み挙動に合わせたもの、純粋関数は外部 `ldn_nl80211` 依存だった | 純粋関数の依存先を切替可能にし、自作 `ldn_protocol` を opt-in で使えるようにした。不正な認証フレームで落ちないよう復号失敗をログして捨てるガード追加 |
| `ldn_host.py` | 本プロジェクト実装（統合、カタログ要約、進捗・完了検出、観測モードガード）。外部4モジュールの接続点 | `PcServerModules` に内蔵実装の選択を追加。不要な外部モジュールは要求も import もしない。既定は従来どおり4モジュール必須 |
| `cli.py` | 自作 | `--builtin-ldn` / `--builtin-delivery` / `--builtin-protocol` 追加。`--delivery-dry-run --builtin-delivery` のときだけ `--pc-server-dir` 省略可。既存フラグの意味は不変 |
| `ldn_protocol.py` | **今回新規に自作**。公開 LDN 仕様（NintendoClients Wiki、Switchbrew LDN services）とプロジェクト docs、既存インターフェースから実装。AES-128 も自前実装で外部依存なし | opt-in。秘密情報の抽出は含まない（抽出済み素材を受け取るだけ） |
| `delivery_protocol.py` | **今回新規に自作**。公開 CNMT / NIM Contents Delivery / SystemDeliveryInfo 仕様とプロジェクト docs、既存インターフェースから実装 | opt-in。カタログ生成、delivery_info 生成、nim 配信を含む |
| `compare_builtin.py` | **今回新規に自作**（検証用ツール） | 従来経路と内蔵実装の出力一致を PASS/FAIL のみで表示。鍵素材は表示しない |

### app/

| コンポーネント | 由来判定 | 取った措置 |
|---|---|---|
| `main.py` | 自作（tkinter GUI、設定、検証、書き込み、配信ワーカー、進捗解析、ガイド、確認ダイアログ） | 今回は変更なし。今夜の実機テストのため GUI は従来経路のまま。PC_SERVER フォルダ必須の検証も従来どおり |
| `i18n.py` | 自作 | 変更なし |
| `port_scan.py` | 自作 | 変更なし |
| `tools/make_icon.py` / `tools/verify_exe_icon.py` | 自作 | 変更なし |
| `nx2esp_app.spec` | 自作（PyInstaller） | 内蔵2モジュールを hidden imports に追加。prod.keys / FW / PC_SERVER / settings は同梱しない前提は不変。`cryptography` 同梱は外部 `nx1_keys.py` が実行時に import するため当面必要 |

### firmware/（今回は棚卸しのみ、書き直しなし）

| 項目 | 判定 |
|---|---|
| `firmware/main/*.c/.h`（app_main / promisc / proto / radio_ap / static_key / tcp_relay / usb_link） | 本プロジェクト実装。docs とコード検索の範囲で pokeldn（AGPL-3.0）のコードは見つからなかった。言及は「使わない」判断記録と比較のみ |
| 静的 CCMP 鍵インストール | ESP-IDF 内部入口（`esp_wifi_set_ap_key_internal`、`esp_wifi_wpa_ptk_init_done_internal`、`esp_wifi_internal_reg_rxcb`、`esp_wifi_internal_tx` 等）を自前宣言して呼ぶ形。pokeldn 型の `wpa_funcs` コールバック表差し替えは採用していない |
| hostap パッチ | `wpa_authenticator` をシグネチャ走査で特定し、`conf.wpa` 2→0 の遅延と per-station `wpa_sm` EAPOL タイムアウト状態の中和、切断/AP停止時の復元を行う自前パッチ。内部 ABI/レイアウト依存のため ESP-IDF は v6.1.x 固定が前提 |
| ESP-IDF 本体 | Apache-2.0。ただし内部 API 利用のため、配布時は対応バージョン明記が必要 |

### 外部依存として残るもの（GPL 扱いが残る）

| モジュール | 状態 | 理由 |
|---|---|---|
| `nx1_keys.py`（秘密情報抽出） | **未置換。実機動作には必須** | prod.keys と Switch 1 FW ダンプからの抽出手順（対象タイトル、NCA 復号、オフセット/パターン、世代対応）がプロジェクト docs にも公開仕様にも十分にない。推測で書くと鍵導出が壊れるため、仕様が確定するまで外部依存として残す |
| `lcs_host.py`（LCS ロビー） | 自作 `lcs_protocol.py` を用意（第二段、2026-12-07）。ただし既定は従来経路 | LCS_PROTOCOL.md のレイアウト（256バイト広告データ、8バイトフレーミング、メッセージID/ペイロード）と成功ログのシーケンスから実装。compare_builtin のバイト比較と実機確認が済むまでは既定化しない |
| `ldn_nl80211.py`（LDN 純粋関数部分） | 自作 `ldn_protocol.py` を用意。ただし既定は従来経路 | 実機比較が済むまでは既定化しない。Linux 無線層そのものは元々 ESP32 で置換済み |
| `nx2_pc_server.py`（カタログ/delivery_info/nim） | 自作 `delivery_protocol.py` を用意。ただし既定は従来経路 | 同上。加えて `.cnmt` ファイル名の前提（下記）確認が必要 |

## 自作実装の仕様根拠

原本コードの写しや行単位の言い換えはしていない。使ったのは
相互運用に必要な機能的事実（プロトコル定数、メッセージ形式、
鍵導出手順）と公開仕様、プロジェクト docs、観測済みログ形式。

- LDN: NintendoClients Wiki「LDN Protocol」
  https://github.com/kinnay/NintendoClients/wiki/LDN-Protocol
  Switchbrew「LDN services」https://switchbrew.org/wiki/LDN_services
- CNMT: Switchbrew「CNMT」https://switchbrew.org/wiki/CNMT
- nim Contents Delivery: Switchbrew「NIM services」
  https://switchbrew.org/wiki/NIM_services
- SystemDeliveryInfo: Switchbrew「NS services」
  https://switchbrew.org/wiki/NS_services
  および libnx `NsSystemDeliveryInfo` の公開レイアウト
- CCMP: IEEE 802.11 CCMP（AES-CCM、8バイト MIC、標準 AAD 構成）
- AES-128: FIPS-197 テストベクタで検証

## 検証状況

- 既存テスト全件（host/tests/、app/tests/）通過。
- 新規テスト追加:
  - `host/tests/test_builtin_ldn.py` — AES ベクタ、鍵導出の
    決定性/感度、参加者・広告レイアウト、広告 action の
    往復と改竄検出、認証復号/応答、チャレンジ往復、
    切断フレーム、ARP、CCMP 往復と改竄検出。
  - `host/tests/test_builtin_delivery.py` — 合成 CNMT フォルダで
    フル/exFAT-only カタログ選択、SHA-256 検証と改竄拒否、
    未検証時のダイジェスト仮置き、delivery_info レイアウトと
    HMAC、nim ハンドラ（meta/content/progress/exit、dry-run）、
    CLI フラグと PC_SERVER なし dry-run、選択的モジュール読込。
- exFAT dry-run は合成フォルダで確認済み。実フォルダでの
  従来経路との件数比較はかずまの PC で行う必要がある
  （ファームウェアをエージェント環境に持ち込まないため）。
- 比較用ツール `host/nx2esp/compare_builtin.py` を追加。
  かずまの PC 上で従来経路と内蔵実装の鍵導出・広告・認証応答・
  カタログ要約・delivery_info を比較し、PASS/FAIL と件数だけを
  表示する（鍵・導出鍵・HMAC・ダイジェストは表示しない）。
  実機で内蔵実装を使う前に、まずこれを通す。

## 未検証・要確認（実機比較前に潰す点）

1. **鍵導出の対応付け**: 抽出済み素材の各フィールド
   （`master_key_00`、生成ソース、`ldn_advertise_source`、
   `ldn_data_source`、`ldn_challenge_key`）を公開手順の
   入力鍵へどう対応させるかは docs とインターフェースからの
   推定。従来経路と同じ鍵が出ることの確認が必須。
   秘密素材そのものを比較に使わず、同一入力に対する
   導出結果の一致/不一致だけを見る形が安全。
2. **AES-CTR カウンタ繰り上がり**: 128ビット全体を
   ビッグエンディアンで増やす前提。広告長では差が出にくいが
   従来経路とのバイト比較で確認する。
3. **認証エラーレスポンス**: エラー時はペイロードなし
   （Switchbrew 記述）とした。従来経路の実挙動と違う可能性。
4. **チャレンジのエンディアン**: token/nonce/device ID を
   ビッグエンディアンとした。qlaunch は token=0・
   チャレンジ空のため本経路では影響しない見込み。
5. **802.11 action フレームヘッダ**: 標準形で実装。
   従来経路の実フレームとの比較が望ましい。
6. **CCMP**: QoS/HTC/AAD の細部は単体往復のみ。
   実キャプチャでの復号確認が望ましい。
7. **カタログの `.cnmt` ファイル名前提**: 内蔵カタログは
   `<meta-content-id>.cnmt` と `<meta-content-id>.cnmt.nca` の
   対応付けを前提とする。実フォルダが別命名なら明確なエラーで
   止まり、従来経路へ戻す。実フォルダでの dry-run 件数
   （files/metas/total/sysupdate_ver/has_exfat）が従来経路と
   一致するか確認する。exFAT-only の期待は
   SystemUpdate メタ + BootImagePackageExFat メタ + その内容
   （約5MiB）だが、正確なファイル数は実フォルダで確定する。
8. **delivery_info の固定値**: プロトコル版 1/1、地域 1
   （global）、platform フィールド、SystemUpdate ID 有効
   フラグ、旧 ID は Switch 1 SystemUpdate タイトル、とした。
   従来経路生成物とのバイト比較（HMAC 含む）が望ましい。
   HMAC 鍵そのものは比較に持ち出さない。
9. **nim の細部**: ContentMetaKey レイアウト、
   PackagedContentInfo の size/attributes 符号化、dry-run の
   停止位置（最初のメタ NCA 配信後）、チケット要求
   （SystemUpdate では来ない想定。来たら明示エラー）。
10. **秘密抽出**: `nx1_keys.py` は未置換。これが残る間は
    「PC_SERVER 不要」とは言えない。配布文面でも正直に書く。
    LCS は第二段で自作したが、広告データの未使用領域や
    ロビー状態の細部は compare_builtin のバイト比較
    （lcs_advertise_data / lcs_join_ack / lcs_lobby_state /
    lcs_parse_join）で従来経路と一致確認してから実機へ。

## 同梱物チェック

- `.gitignore` は prod.keys / `*.keys` / `*.nca` / `*.cnmt` /
  FW・ダンプフォルダ / `PC_SERVER/` / firmware_bins の bin /
  build 出力 / settings.json 等を除外する設定のまま。
- 今回の追加ファイルに prod.keys、ファームウェア、ダンプ、
  原本 PC_SERVER ソース、個人パス、鍵素材は含まれていない。
- 既存 docs の個人 PC 実パス（exfat-mode.md、gate3-test.md）は
  従来どおり公開前置換の対象。今夜の作業後に置換する。
