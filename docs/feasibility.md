# 実現可能性調査 要約（2026-12-06）

## 結論

**条件付きで実現可能。想定より見通しは明るい。**

決定的な理由は、先行事例 **pokeldn** が「Windows アプリ＋ESP32
無線フロントエンドで LDN ホスト／参加を偽装し、実機 Switch /
Switch 2 と通信する」構成をすでに実証・配布していること。
残る主な課題は次の 3 点。

1. 約 771MB 転送の所要時間（実測ベースで 15〜25 分）と
nim 側タイムアウトの有無
2. PC_SERVER ソース確認が必要な未確定点
（[open-questions.md](open-questions.md) 参照）
3. ライセンスの組み合わせ整理（NX2 系 GPL-2.0 と pokeldn AGPL-3.0）

## 事実（公開情報で確認済み）

### PC_SERVER と LDN 仕様

- PC_SERVER は Pure-Python の Linux 専用 Wi-Fi LDN サーバー。
要求仕様は USB ドングルが AP + passive monitor +
CONTROL_PORT_OVER_NL80211 対応であること（テスト済み RTL8192EU 等、
いずれも 2.4GHz 専用チップ）。
- LDN ホストは AP として振る舞い、vendor-specific action frame
（Category 127、OUI 00:22:AA）を 100ms ごとにブロードキャストして
発見される。beacon の SSID は隠蔽され、カスタムデータは
action frame 側にある。beacon がないと Station は接続時に
probe-request を送らないため beacon も必要。
- チャンネルは 2.4GHz: 1/6/11、5GHz: 36/40/44/48 が許可範囲で
デフォルトは 2.4GHz。**5GHz 必須ではない**ため ESP32-S3
（2.4GHz 専用）でも原理的に問題ない。
- アソシエーション後の IP は 169.254.X.Y（ホストが.1、DHCP なし）。
ポートは UDP/TCP 55555（発見・制御）／TCP 55556（nim Contents Delivery）。
- 転送量は 449 ファイル・約 771.5MB。Linux 版実績は
Phase 1（メタデータ検証）約 65〜70 秒、Phase 2（本体）約 4〜6 分。
- LDN アソシエーションは標準 WPA2-PSK ではない。open system
authentication の後、Ethertype 0x88B7 の暗号化認証フレームで認証し、
データフレームは advertisement 由来の静的 CCMP 鍵
（4-way handshake なし）で暗号化される。鍵導出には prod.keys 内の
master_key 系と generation source が必要。
- Protocol は 1=NX（AES-CTR、master_key_00 系）、
3=NXAndOunce（AES-GCM、master_key_12 系）、4=S2 専用。
キャリアが S1 ゲームでホストが「Switch 1 のふり」をする NX2 構成では
Protocol 1 の可能性が高い（推測、ソース確認が必要）。

### ESP32-S3 の可否

| 項目 | 判定 | 根拠 |
|---|---|---|
| action フレーム生送信（LDN 広告） | 可 | `esp_wifi_80211_tx()` が beacon/probe/action/非QoSデータに対応。フレーム長 24〜1500 バイト |
| SoftAP＋action 生送信＋promiscuous 受信の同時動作 | API 上は可 | promiscuous は AP 動作中も有効化可能。ただしスループットへの大きな影響警告あり。フィルタ必須 |
| vendor IE 付与 | 可（通常不要） | `esp_wifi_set_vendor_ie()` あり。LDN データは action frame 側 |
| チャンネル 1/6/11 固定 | 可 | AP 単独モードで固定。AP+STA 併用はチャンネル拘束のため使わない |
| 暗号化・QoS データフレームの生送信 | 不可 | データ経路はドライバの Ethernet 経路を通す |
| 静的 CCMP 鍵インストール | 公開 API では不可 | pokeldn が ESP-IDF 非公開 `wpa_funcs` 差し替え＋内部 API で実現。ESP-IDF v6.1 blob ABI に固定 |
| 約 771MB 転送時間 | 約 15〜25 分 | ボトルネックは USB Full Speed（12Mbps）。実測 0.52〜0.88MB/s 級 |

### 先行事例

- **pokeldn**: ESP32 を無線機として実機 Switch / Switch 2 と
LDN/Pia 通信。ホストにも参加側にもなれる。デスクトップアプリは
Windows/macOS/Linux 対応、無線ファームウェア内蔵でアプリ内から
ボードへ書き込み可能。利用者に求めるのは自分の prod.keys のみ。
ライセンス AGPL-3.0。詳細は [pokeldn-notes.md](pokeldn-notes.md)。
- **Civ-Autoloader**: ESP32-S3（16MB）単体で Civ7 の LDN ロビーに
参加側として入る実証。鍵の扱い（書き込み時に利用者の prod.keys を
専用パーティションへ書く方式）と配布形態の参考。
本プロジェクトに必要な「ホスト側」の実証主軸は pokeldn。

## ブロッカー（深刻度順）

1. **静的 CCMP 鍵インストールの非公開 API 依存**
pokeldn の解法流用か同等実装が必要。流用時は AGPL-3.0 の義務が発生。
2. **転送時間 15〜25 分と nim タイムアウト**
Linux 版 4〜6 分の 3〜5 倍。nim が低速転送を許容するか未確認。
3. **PC_SERVER ソース未確認の仕様**
Protocol 種別、lcs application data レイアウト、55555 プロトコル等。
4. **SoftAP beacon の細部差異**
隠蔽 SSID 要素長（ESP32 は長さ 0、実機は 32 バイトゼロ）、
Rates 順序、HT/WMM 要素。pokeldn 対象タイトルでは受け付けられたが、
Switch 2 の lcs が受け付けるか未知数。
5. **advertisement 送信レート**
実機は HT MCS3 で送出。ESP32 側レート事前設定と実機受付確認が必要。
6. **5GHz**デフォルト 2.4GHz で問題にならない。
7. **鍵導出の分担**
pokeldn 型（暗号・認証・鍵導出は Windows 側）が配布・更新に有利。

## 配布形態の評価

- Windows exe（PyInstaller 等）に ESP32 ファームウェア bin と
書き込み機能を内蔵する一体型が、pokeldn という実証済み前例のある最良形。
esptool 同梱時は GPLv2+ のライセンス義務確認が必要。
- ライセンス：NX2 系は GPL-2.0 表記（only / or later は未確認）。
pokeldn は AGPL-3.0。組み合わせ時の互換性問題を配布前に決める必要がある
（[open-questions.md](open-questions.md) 参照）。
- prod.keys とファームウェア NCA は同梱不可。全先行プロジェクトが
「利用者が自分の本体から用意」方式。配布しても
「改造済み Switch 1 由来の鍵」という関門は利用者側に残る。

## 出典

- GBAtemp スレッド（NX2 Local Updater）:
https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/
- switchbrew LDN services: https://switchbrew.org/wiki/LDN_services
- NintendoClients Wiki LDN Protocol:
https://github.com/kinnay/NintendoClients/wiki/LDN-Protocol
- pokeldn: https://pokeldn.app/ /
https://github.com/easyworld/pokeldn /
https://github.com/easyworld/pokeldn/blob/HEAD/docs/hardware_esp32.md
- pokeldn LDN 解説: https://decryptu.github.io/pokeldn/ldn.html
- Civ-Autoloader: https://github.com/SeanHeuc/Civ-Autoloader/blob/main/README.md
- Espressif ESP-IDF 公式（Wi-Fi Vendor Features）:
https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/wifi-driver/wifi-vendor-features.html
