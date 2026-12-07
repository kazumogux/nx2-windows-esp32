# アーキテクチャ設計（実装フェーズ、2026-12-06）

Windows ホスト（Python）と ESP32-S3 ファームウェア（ESP-IDF C）の
役割分担、USB CDC 上の制御プロトコル、データフローを定める。
前提は README / feasibility.md / open-questions.md の確定事項に従う。

## 全体構成

```
[Switch 2] <-LDN 2.4GHz ch1/6/11-> [ESP32-S3] <-USB CDC (Full Speed)-> [Windows ホスト]
 純正・オフライン                    無線フロントエンド                  プロトコルロジック
                                     ・SoftAP (SSID隠蔽, RSN/CCMP)       ・秘密情報抽出 (nx1_keys)
                                     ・広告 action frame 周期送出        ・鍵導出 (LdnKeyDerivation 相当)
                                     ・静的CCMP鍵インストール            ・広告生成 (暗号化含む)
                                     ・0x88B7 / ARP の捕捉と中継        ・LDN認証 (AuthRequest検証/応答生成)
                                     ・lwIP で TCP 55555/55556 終端     ・lcs ロビー (lcs_host)
                                     ・ストリームを USB へ中継          ・nim 配信 (nx2_pc_server)
```

## 役割分担と判断理由

### 鍵導出・暗号処理は Windows 側

- prod.keys と Switch 1 FW ダンプは利用者 PC ローカルにのみ置く。
  ESP32 へ渡すのはセッションごとに導出した **data_key（16B）のみ**。
  広告暗号化・LDN 認証・challenge 検証はすべてホスト側で行い、
  ESP32 は暗号済みフレーム／平文 Ethernet フレームを運ぶだけにする。
- 理由: (1) 配布ファームウェアに秘密情報を一切含めない、
  (2) プロトコル修正をホスト側更新だけで完結できる、
  (3) ボードを他人に渡しても鍵が残らない（data_key は RAM のみ、
  停止時に消去、セッションごとに server_random から再導出）。
- 第一関門（広告表示のみ）では data_key すら ESP32 へ渡さない。
  広告フレームはホストで完成させ、ESP32 は生送信を繰り返すだけ。

### TCP 終端は ESP32 側（lwIP）— 主要判断

lcs_host / nx2_pc_server は実 TCP ソケット前提のコードで、
ホスト IP 169.254.<net_id>.1 は Windows の実インターフェースに存在しない。
選択肢は 3 つあった。

| 方式 | 長所 | 短所 |
|---|---|---|
| (A) Wintun 等の仮想 TUN + Windows IP スタック | 既存コード無改変 | 管理者権限・ドライバ配布（ライセンス含む）が重い |
| (B) ホスト側ユーザースペース TCP 実装 | 配布が軽い | TCP 再送・ウィンドウ制御の自前実装と検証が重い |
| (C) **ESP32 lwIP で TCP 終端し、ストリームを USB 中継（採用）** | 実績ある TCP 実装を使える。ホストはソケット互換シムで既存ロジックを載せられる | ESP32 側バッファ／フロー制御設計が必要 |

採用は (C)。ESP32 の AP ネットイフに静的 IP 169.254.<net_id>.1/24 を
設定し（DHCP サーバーは無効）、TCP 55555 / 55556 を listen する。
接続ごとに conn_id を割り当て、USB 上でストリーム中継する。
ホスト側は `VirtualSocket`（sendall/recv/settimeout/accept 等の
socket 互換インターフェース）で lcs_host / nx2_pc_server を動かす
（接続方法の詳細は radio-interface.md）。

ARP については、LDN 認証完了後にホストが peer の IP/MAC を
`SET_PEER` コマンドで ESP32 へ通知し、lwIP に静的 ARP エントリを
登録する。Switch 2 の ARP broadcast（ToDS=0/FromDS=0）は通常 AP が
落とすため、promiscuous 捕捉 → ホストで復号・判定 → Ethernet 経路で
ARP reply を返すプロキシを併設する（Linux 版 `_ap_mon_helper_loop` 相当）。
認証直後の proactive ARP reply（Linux 版が実施）もホストから送る。

### 0x88B7（LDN 認証フレーム）の経路

Station からの Ethertype 0x88B7 データフレームは、静的 CCMP 鍵で
ドライバが復号した Ethernet フレームとして捕捉するのが本命
（ESP-IDF の内部 RX コールバックで Ethertype を見て横取りし、
lwIP へは渡さない）。未認可 Station のデータフレームをドライバが
どこまで上げるかは第二関門の実機検証項目。
フォールバックは promiscuous 捕捉した暗号化フレームをホストへ転送し、
ホスト側で CCMP 復号する経路（Linux 版 ap-tap 相当）。

### 静的 CCMP 鍵インストール（自前実装方針）

- 公開 API では不可。ESP-IDF 自体のソース
  （components/wpa_supplicant/esp_supplicant/src/esp_wifi_driver.h）に
  宣言がある内部関数 `esp_wifi_set_ap_key_internal(alg, addr, idx, key, key_len)`
  を自前で宣言して呼ぶ方針とする。pokeldn（AGPL-3.0）のコードは
  参照・コピーしない。ESP-IDF は Apache-2.0 で、内部ヘッダの
  宣言・構造体定義を読むことは問題ない。
- Linux 版の鍵配置に合わせる: AP 起動時に group key（idx=1、
  マルチキャスト既定）、Assoc 時に pairwise key（idx=0、相手 MAC 指定）。
  どちらも同じ data_key。
- 併せて解決が必要なのが **4-way handshake の抑止と Station 認可**。
  ESP-IDF の SoftAP（WPA2_PSK）は Assoc 後に EAPOL を開始し、
  タイムアウトで切断し得る。Switch 2 は EAPOL に応答せず 0x88B7 で
  認証するため、authenticator の開始を止める／認可済みに見せる
  手段が要る。候補は ESP-IDF の wpa コールバック登録
  （`esp_wifi_register_wpa_cb_internal` と `struct wpa_funcs`、
  いずれも ESP-IDF ソースで定義を確認して自前実装する）。
  ESP-IDF バージョンで内部 ABI が変わり得るため、**ESP-IDF の
  バージョンを固定し、ビルド時にバージョンチェックで弾く**。
- この部分は第二関門の最大の技術リスク。第一関門（表示のみ）では
  不要なので、関門ごとに切り分けて進める。

## USB CDC 制御プロトコル

ネイティブ USB の CDC ACM（Windows では COM ポート）上に、
自前のフレーミングでコマンド／イベント／ストリームを多重化する。

### フレーミング

- 1 メッセージ = COBS エンコードした `[type:u8][seq:u8][payload...][crc32:u32 LE]`
  の後に 0x00 デリミタ。CRC32 は type〜payload に対して計算する。
- COBS は 0x00 を含まない符号化で、ストリーム中の再同期が容易。
  最大メッセージ長は 16KB + ヘッダ（データプレーンの塊サイズ上限）。
- seq はコマンドの応答対応付け用。イベント／ストリームは seq=0。
- ホスト→ESP32 のデータストリームにはクレジット制フロー制御を
  かける（後述）。

### メッセージ一覧

ホスト → ESP32（コマンド。原則 ACK/NAK 応答あり）:

| type | 名前 | payload | 用途 |
|---|---|---|---|
| 0x01 | HELLO | proto_ver:u8 | 接続確認。応答で FW バージョン・チップ・MAC を返す |
| 0x02 | AP_START | channel:u8, ssid[32], ssid_len:u8, host_ip[4] | SoftAP 起動（SSID=hex文字列、隠蔽、WPA2/CCMP） |
| 0x03 | AP_STOP | - | SoftAP 停止、鍵消去 |
| 0x04 | SET_ADVERTISEMENT | interval_ms:u16, frame[] | 広告 802.11 フレームを設定し周期送出開始。空で停止 |
| 0x05 | RAW_TX | frame[] | 802.11 フレーム単発送信（action 等） |
| 0x06 | SET_DATA_KEY | key[16] | 静的 CCMP 鍵（セッション用、RAM のみ） |
| 0x07 | INSTALL_PAIRWISE_KEY | mac[6] | Assoc 済み Station へ pairwise 鍵を入れる |
| 0x08 | ETH_TX | frame[] | Ethernet フレーム送信（0x88B7 応答、ARP reply 等） |
| 0x09 | SET_PEER | ip[4], mac[6] | 静的 ARP 登録＋認可マーク |
| 0x0A | LISTEN | port:u16 | TCP listen 開始（55555 / 55556） |
| 0x0B | STREAM_DATA | conn_id:u8, data[] | TCP ストリーム送信データ |
| 0x0C | STREAM_CLOSE | conn_id:u8 | TCP 切断 |
| 0x0D | STREAM_CREDIT | conn_id:u8, credit:u32 | 受信クレジット追加（ESP32→ホスト方向） |
| 0x0E | SET_PROMISCUOUS | enable:u8, filter_flags:u8 | promiscuous 捕捉の有効化とフィルタ指定 |
| 0x0F | DEAUTH | mac[6] | Station 切断 |
| 0x10 | GET_STATS | - | 送受信カウンタ・ヒープ・キュー深さ |

ESP32 → ホスト（応答／イベント）:

| type | 名前 | payload | 用途 |
|---|---|---|---|
| 0x81 | ACK | cmd_type:u8, status:i32, data[] | コマンド応答（HELLO 応答はここに情報） |
| 0x82 | EVENT_STA_CONNECTED | mac[6], aid:u8 | Assoc 完了 |
| 0x83 | EVENT_STA_DISCONNECTED | mac[6], reason:u16 | 切断 |
| 0x84 | EVENT_ETH_RX | frame[] | 0x88B7 等、横取りした Ethernet フレーム |
| 0x85 | EVENT_RAW_RX | rssi:i8, channel:u8, frame[] | promiscuous 捕捉フレーム（ToDS=0 ARP 等） |
| 0x86 | EVENT_TCP_ACCEPT | conn_id:u8, port:u16, peer_ip[4], peer_port:u16 | TCP 接続受理 |
| 0x87 | STREAM_DATA | conn_id:u8, data[] | TCP ストリーム受信データ |
| 0x88 | EVENT_TCP_CLOSED | conn_id:u8, reason:u8 | TCP 切断 |
| 0x89 | STREAM_CREDIT | conn_id:u8, credit:u32 | 送信クレジット追加（ホスト→ESP32 方向） |
| 0x8A | LOG | text[] | ファームウェアログ（デバッグ用） |

### データプレーンとフロー制御

- nim 配信はホスト→Switch 2 の一方向バルク（約 771MB）。
  ホストは STREAM_DATA を最大 16KB 塊で送り、ESP32 は
  受信バッファ（PSRAM 上のリング、目安 256KB）に空きが出るたび
  STREAM_CREDIT でホストへ通知する。クレジット超過分は送らない。
- ESP32→ホスト方向（lcs メッセージ、nim リクエスト）は少量だが
  同じクレジット制を対称に適用し、USB バッファ溢れを防ぐ。
- TCP 側は Nagle 無効、送信バッファと受信ウィンドウは PSRAM を
  使って大きめに取る（lwIP 設定は sdkconfig.defaults 参照）。

## データフロー

### 広告（第一関門）

1. ホストが秘密情報を抽出し、LcsAdvertiseData（256B）→
   AdvertisementInfo（0x500B）→ 署名＋AES-CTR 暗号化した
   action frame 本体 → 802.11 フレーム全体を組み立てる。
2. `AP_START`（ch、SSID hex、host_ip）→ `SET_ADVERTISEMENT`
   （完成フレーム＋100ms 周期）で ESP32 が自律送出する。
   USB 経由で 100ms ごとに送る方式はジッタと負荷の面で不利なため、
   フレームは ESP32 側に保持させて周期送出させる。
   Linux 版も nonce は状態変化時のみ進み、同一フレームの再送が
   基本形なので、この方式で等価になる。シーケンス番号は
   ドライバのシステムシーケンスに任せる（en_sys_seq=true）。
3. 状態変化（参加者数、accept_join、lobby_state）時はホストが
   新フレームを `SET_ADVERTISEMENT` で差し替える。

### Join〜認証（第二関門）

1. Switch 2 が probe/auth/assoc（ESP-IDF SoftAP が処理）。
   `EVENT_STA_CONNECTED` でホストへ通知。
2. ホストが `INSTALL_PAIRWISE_KEY` で静的鍵を入れ、
   Switch 2 からの 0x88B7 AuthRequest を `EVENT_ETH_RX` で受ける。
3. ホストが検証（local_comm_id / scene_id / ssid / server_random /
   challenge_token=0）し、AuthResponse を `ETH_TX` で返す。
4. 認証成功後、peer IP（169.254.<net_id>.<aid+1>）を決め
   `SET_PEER`、proactive ARP reply を `ETH_TX` で送る。
5. 以後 TCP 55555（lcs）→ 55556（nim）が lwIP 経由で流れ、
   ホストの VirtualSocket に届く。ARP broadcast は
   promiscuous 経路でホストが応答する。

## スループット見積もりと USB Full Speed 制約

- ボトルネックは USB Full Speed（12Mbps）。CDC 実効は先行事例の
  実測で約 0.82〜0.88MB/s。771MB で約 15 分、Wi-Fi 側の再送や
  プロトコル往復を含め 15〜25 分見込み（feasibility.md と同じ）。
- 対処:
  - USB メッセージ塊を 16KB と大きくし、COBS/CRC のオーバーヘッドを
    1% 未満に抑える。
  - クレジット制で ESP32 バッファを常に満たし、USB バスを遊ばせない。
  - promiscuous 捕捉はフィルタを絞る（ToDS=0 の小さいデータフレーム
    と管理フレームのみ転送）。バルク転送中のユニキャストデータは
    promiscuous 経由でホストへ送らない。
  - 広告送出は ESP32 自律（USB 帯域を使わない）。
  - nim 側タイムアウト有無は未確認（open-questions.md）。
    第三関門の小規模転送で実効速度を測り、外挿で判断する。

## セキュリティ／配布上の設計制約

- ファームウェア・ホストアプリとも秘密情報を同梱しない。
  data_key はセッションごとに導出し RAM のみに置く。
- ホストの既定モードは「広告のみ（表示確認）」。Join 受付や
  配信を有効化するには明示フラグを要求する（host/README.md 参照）。
- ライセンス: NX2 系 GPL-2.0（only 相当として扱う）、ESP-IDF
  Apache-2.0、pokeldn コードは不使用。LDN 純粋関数と
  カタログ/delivery_info/nim は自作実装を opt-in で用意したが
  既定は従来経路で、秘密情報抽出と LCS ロビーは未置換。
  棚卸しと残課題は license-inventory.md、配布形態の最終整理は
  open-questions.md の論点に従う。
