# 無線層インターフェース境界（PC_SERVER ソース読解結果、2026-12-06）

アップロード済み PC_SERVER ソース 5 ファイル
（nx2_ldn_server.py 625行 / ldn_nl80211.py 1771行 / lcs_host.py 472行 /
nx2_pc_server.py 651行 / nx1_keys.py 509行）を読み、
「どの部分をそのまま Windows ホストで使い、どの呼び出しを
ESP32 経由に置き換えるか」を整理する。コードの転載はせず、
インターフェース仕様として記述する。

> 更新（2026-12-07）: LDN 純粋関数とカタログ/delivery_info/nim は
> 公開仕様からの自作実装（`ldn_protocol.py` /
> `delivery_protocol.py`）を opt-in で選べるようになった。
> 既定は従来経路のままで、秘密情報抽出と LCS ロビーは未置換。
> 現在の判定は docs/license-inventory.md を正とする。
> 以下は 2026-12-06 時点の境界整理の記録。

## モジュール別の扱い

| モジュール | 役割 | Windows+ESP32 版での扱い |
|---|---|---|
| nx1_keys.py | prod.keys＋NX1 FW から秘密情報 4 種＋鍵素材を RAM 抽出（HOS 16.0.0–23.5.0） | **無改変でホスト利用**。OS 依存なし（zipfile / struct / AES のみ）。パスを受け取る設計のまま |
| lcs_host.py | TCP 55555 ロビー、LcsAdvertiseData 生成 | ロジック無改変。ただし実ソケット前提のため VirtualSocket シム経由で動かす（後述） |
| nx2_pc_server.py | FW カタログ、delivery_info 生成、TCP 55556 nim 配信 | 同上。ファイル読みと sendall が中心でシムと相性が良い |
| ldn_nl80211.py | LDN 無線層（nl80211 AP、広告、認証、ARP プロキシ） | **分割する**。暗号・フレーム生成の純粋関数はホスト利用、nl80211 操作とカーネル AP 前提の部分は ESP32 バックエンドに置換 |
| nx2_ldn_server.py | 統合オーケストレータ、CLI | 構成を踏襲して新規に書く（host/ 側）。Linux 固有部（root 必須、iface 検出）は除去 |

## ldn_nl80211.py の分割

### ホスト側に残す（純粋関数・暗号。OS 非依存）

- `LdnKeyDerivation`: advertise_key / data_key 導出。
  入力は Nx1Secrets のフィールド群のみ。
- `encode_advertisement_info_v1`: 0x500 バイト平文の組み立て
  （server_random、security_mode、accept_policy、band/channel、
  参加者 8 枠、application_data 最大 384B、challenge）。
- `encode_advertisement_action` / `decode_advertisement_action`:
  network_id（local_comm_id / scene_id / ssid 16B）の符号化、
  SHA-256 署名、AES-CTR 暗号化。action 本体は
  先頭 12B のベンダプレフィックス＋40B サブヘッダ＋
  暗号化された (32B digest + 0x500B 平文)。
- `build_action_frame`: 802.11 ヘッダ付与。ESP32 へ渡す完成形はこれ。
- `decode_auth_frame` / `encode_auth_response` /
  `decode_challenge_request` / `encode_challenge_response` /
  `encode_disconnect_frame`: 0x88B7 認証プロトコルの符号化・検証材料。
- `parse_arp_request` / `build_arp_reply_eth`: ARP プロキシ用。
- `pack_ccmp_data_frame` / `unpack_ccmp_data_frame`:
  promiscuous 捕捉フレームの復号（ARP 判定）に使う。
  送信側 pack はフォールバック経路でのみ必要。
- `ParticipantInfo` と参加者管理、SSID（ランダム 16B）とその hex 表現、
  server_random、network_id（2–127）、host_ip の生成ロジック。

### ESP32 バックエンドに置き換える（nl80211 / カーネル AP 依存）

`LdnAccessPoint` の公開面は小さい。オーケストレータ
（nx2_ldn_server.serve_live）が使うのは以下だけ。

- コンストラクタ: channel、secrets、application_data、mode 等
- `start()` / `stop()`
- `set_application_data(bytes)` / `set_accept_policy(int)`
- `host_ip` 属性
- コールバック `on_station_authenticated(peer_ip, mac, username)` /
  `on_station_left(mac)`（現行 serve_live では未使用だが定義あり）

内部の置換対応表:

| Linux 版の内部処理 | ESP32 版の置換先 |
|---|---|
| `NL80211_CMD_START_AP`（SSID hex、隠蔽 SSID zero contents、beacon head/tail、RSN CCMP、control port 有効化） | `AP_START` コマンド → ESP-IDF SoftAP（ssid=hex、ssid_hidden、authmode WPA2_PSK、pairwise CCMP） |
| `NEW_KEY idx=1`（group key、マルチキャスト既定） | `SET_DATA_KEY` → 内部 API で group key インストール |
| `_register_mgmt_frames` + `_event_loop`（probe/auth/assoc/disassoc/deauth 受信） | ESP-IDF SoftAP が auth/assoc を処理。接続・切断は `EVENT_STA_CONNECTED/DISCONNECTED` |
| `_handle_mgmt_rx` の probe 応答・open auth 応答・assoc 応答生成 | 不要（ドライバ処理）。beacon/probe 応答の IE 差異は実機検証項目 |
| `_handle_assoc_req` 内の `NEW_STATION` + `NEW_KEY idx=0`（pairwise） | `EVENT_STA_CONNECTED` を受けてホストが `INSTALL_PAIRWISE_KEY` |
| `_send_advertisement`（NL80211_CMD_FRAME または monitor 注入、100ms 周期） | `SET_ADVERTISEMENT` でフレームを ESP32 に保持させ自律周期送出（esp_wifi_80211_tx、en_sys_seq=true） |
| `_send_control_port_frame`（Ethertype 0x88B7 送信） | `ETH_TX`（Ethernet フレームとしてドライバ経路で暗号化送信） |
| control port 受信（0x88B7 AuthRequest / Disconnect） | `EVENT_ETH_RX`（内部 RX コールバックで横取り）。フォールバックは promiscuous＋ホスト復号 |
| `_handle_control_port_rx` の検証ロジック（version、local_comm_id、scene_id、ssid、server_random、challenge） | **ホストに残す**。入出力だけ差し替える |
| `SET_STATION AUTHORIZED` フラグ、`ip neigh replace`（静的 ARP） | `SET_PEER` → 静的 ARP 登録＋認可マーク（認可の実現手段は要検証） |
| proactive ARP reply（AF_PACKET 送信、認証直後＋150ms 後） | `ETH_TX` で同じ Ethernet フレームを送る |
| `_ap_mon_helper_loop`（monitor で ToDS=0 ARP を捕捉し復号、ARP reply） | promiscuous 捕捉（フィルタ済み）→ `EVENT_RAW_RX` → ホストが復号・判定 → `ETH_TX` |
| カーネル AP のデータ経路（ToDS=1 ユニキャスト、ハードウェア CCMP） | ESP-IDF SoftAP データ経路＋lwIP TCP 終端 → USB ストリーム中継 |
| ap-tap モード（monitor＋TAP＋ソフトウェア CCMP） | 採用しない（速度面で不利。フォールバック設計の参考に留める） |
| `stop()` の disconnect フレーム送信、AP 停止、iface 復旧 | `AP_STOP`（切断通知はホストが ETH_TX で送ってから停止） |

### 注意点（Linux 版と ESP32 版の差異）

- **SSID**: Linux 版はランダム 16B の hex 文字列（32 文字）を
  SSID とし、beacon では zero contents で隠蔽する。ESP32 SoftAP の
  ssid_hidden は SSID 要素長 0 になる見込みで、実機／Linux 版の
  32 バイトゼロと異なる（feasibility.md ブロッカー 4）。
  probe 応答で SSID が返るかも含め第一・第二関門で確認する。
- **AID と peer IP**: Linux 版は AID を自前で割り当て
  peer_ip = 169.254.<net_id>.<aid+1> とする。ESP32 版は
  ドライバ割当の AID をイベントで受け、同じ式で peer IP を決める。
  参加者枠（participants[aid]）の管理はホスト側に残す。
- **advert_nonce**: 状態変化時のみインクリメントし再送する
  Linux 版の挙動に合わせ、ESP32 保持フレームの差し替えは
  状態変化時のみ行う。
- **challenge_token=0**: qlaunch は application ticket を持たない
  システムタイトルで challenge が空。この前提はホスト側検証に残す。

## lcs_host / nx2_pc_server のソケット接続点

- `LcsHostServer(bind_ip, sender_ip, delivery_info, ...)` は
  `serve()` 内で実ソケットを bind/listen/accept し、
  クライアントソケットに recv/send を行う。コールバック
  on_client_joined / on_transfer_started / on_client_left で
  広告更新と連動する（serve_live の `_update_adv`）。
- `handle_nim_client(conn, addr, catalog, dry_run)` は
  接続済みソケットを受け取り、16B ヘッダ＋メタ／コンテンツの
  要求応答を回す。送信は 128KB チャンクの sendall。
- 接続方法（採用案）: ホスト側に `VirtualSocket` シムを用意し、
  lcs_host モジュールの `socket` 参照をシムに差し替えて実行する
  （モジュール自体は無改変）。シムの bind/listen は ESP32 への
  `LISTEN` コマンドに、accept は `EVENT_TCP_ACCEPT` に、
  sendall/recv はクレジット制ストリームに対応付ける。
  配布段階でモジュールを GPL-2.0 の下で取り込む場合は、
  ソケットファクトリ注入への改変も選択肢になる。
- `build_lcs_advertise_data(...)` と `build_delivery_info(...)`、
  `load_firmware_catalog(...)` は純粋寄りの処理で無改変利用できる。
  delivery_info 生成には ns_hmac_key が必要で、これはホスト内のみで使う。

## nx1_keys の接続点

- 入口は `extract_all_nx1_secrets(prod_keys_path, nx1_fw_path) -> Nx1Secrets`。
  フィールドは ns_hmac_key、lcs_passphrase、ldn_advertise_source、
  ldn_data_source、ldn_challenge_key、master_key_00、
  aes_kek_generation_source、aes_key_generation_source。
- ホスト骨格ではパスを受け取ってこの関数を呼ぶ接続点だけを用意し、
  鍵の中身に触れるコードは書かない。抽出結果は RAM のみ、
  ログに出さない（原コードも同じ方針）。
- ESP32 へ渡るのは導出済み data_key のみで、Nx1Secrets 自体は
  ホストプロセス外に出ない。

## 未確定・要検証（この境界に関わるもの）

- ESP-IDF SoftAP が未認可 Station の 0x88B7 データフレームを
  内部 RX コールバックまで上げるか。
- 4-way handshake 抑止と Station 認可の実現手段
  （ESP-IDF 内部 wpa コールバックの自前実装）。
- `esp_wifi_set_ap_key_internal` の引数セマンティクス
  （alg 値、addr=NULL の group key 扱い、idx の意味）を
  ESP-IDF ソース（hostap 側の呼び出し箇所）で確認すること。
- beacon / probe 応答の IE 差異を Switch 2 lcs が受け付けるか。
- 広告 action frame（全体で約 1.37KB）が esp_wifi_80211_tx の
  上限 1500 バイトに収まることの確認（計算上は収まる）。
