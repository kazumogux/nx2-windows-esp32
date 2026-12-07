# Windows ホスト側（Python）骨格

ESP32-S3 無線フロントエンドを制御し、LDN 広告生成・認証・
lcs / nim 配信ロジックを担う。設計は
[../docs/architecture.md](../docs/architecture.md)、
無線層の境界は [../docs/radio-interface.md](../docs/radio-interface.md) 参照。

## 構成

```
host/
├── requirements.txt
├── nx2esp/
│   ├── proto.py              COBS+CRC32 フレーミング（単体テスト済み）
│   ├── esp32_client.py       USB CDC 制御クライアント（コマンド/イベント）
│   ├── carriers.py           キャリアプリセット
│   ├── radio_backend.py      ESP32 無線バックエンド（LDN 広告・認証の流れ）
│   ├── virtual_socket.py     ESP32 TCP 中継上の socket 互換シム
│   ├── ldn_protocol.py       自作 LDN 純粋関数（opt-in、実機未検証）
│   ├── delivery_protocol.py  自作カタログ/delivery_info/nim（opt-in、実機未検証）
│   ├── compare_builtin.py    従来経路と内蔵実装の比較（PASS/FAILのみ表示）
│   ├── ldn_host.py           統合オーケストレータ、実装選択の接続点
│   └── cli.py                起動引数とモード制御
└── tests/
    └── test_*.py
```

## 実装選択（従来経路が既定、自作実装は opt-in）

棚卸しの詳細は [../docs/license-inventory.md](../docs/license-inventory.md)。

既定では、`nx1_keys.py` / `ldn_nl80211.py` / `lcs_host.py` /
`nx2_pc_server.py` は本リポジトリに同梱せず、利用者が自分の
PC に置いた AIO パッケージの `PC_SERVER/` を `--pc-server-dir` で
指定して実行時に読み込む。

- `--builtin-ldn`: LDN 純粋関数（鍵導出、広告符号化、認証
  コーデック、ARP、CCMP 復号）を自作 `ldn_protocol.py` に
  切り替える。外部 `ldn_nl80211.py` は要求も import もしない。
- `--builtin-delivery`: FW カタログ生成、delivery_info 生成、
  nim 配信を自作 `delivery_protocol.py` に切り替える。
  外部 `nx2_pc_server.py` は要求も import もしない。
  `--delivery-dry-run --builtin-delivery` なら PC_SERVER
  フォルダなしで FW フォルダ検証だけできる。
- `--builtin-lcs`: LCS ロビー（広告データ、JOIN/ACK/ロビー状態、
  配信トリガー）を自作 `lcs_protocol.py` に切り替える。
  外部 `lcs_host.py` は要求も import もしない。
- `--builtin-protocol`: 上記3つの省略形。
- 秘密情報抽出（`nx1_keys.py`）は未置換（公開仕様が不足し、
  推測で書くと鍵導出が壊れるため）のため、実機動作には
  PC_SERVER フォルダが依然必要。
- 内蔵実装は単体テスト済みだが実機未検証。実機比較が済むまで
  既定にはしない。GUI アプリは従来経路のまま。

接続点の約束:

- `nx1_keys.extract_all_nx1_secrets(prod_keys_path, nx1_fw_path)`:
  パスだけを渡す。鍵の中身に触れるコードはホスト骨格に書かない。
  抽出結果は RAM のみ、ログに出さない。
- LCS ロビーは socket 参照を virtual_socket のシムに差し替えて
  動かす。nim 配信ハンドラ（従来/内蔵とも）はシムの接続
  オブジェクトをそのまま受け取る。シムのインターフェースは
  両経路で共通。

## 起動方法

前提: Python 3.11+、`pip install -r requirements.txt`、
ファームウェア書き込み済み ESP32 をネイティブ USB 側で接続。

第一関門（広告表示確認のみ、既定モード）:

```
python -m nx2esp --port COM10 ^
  --pc-server-dir C:\path\to\PC_SERVER ^
  --prod-keys C:\path\to\prod.keys ^
  --nx1-fw C:\path\to\Firmware.23.5.0 ^
  --channel 1 --nickname PCUpdater
```

モードは排他で、明示しない限り広告のみ:

- （既定 / `--advertise-only`）第一関門。Join 受付なし、
  data_key も ESP32 へ渡さない。
- `--enable-join` 第二関門。静的鍵を入れて LDN 認証・IP 疎通まで。
- `--enable-delivery --fw-dir ...` 第三関門以降。
  `--manual` / `--dry-run` と組み合わせて使う。
- exFATのみ配信（旧 `--exfat-only`）は2026-12-07に削除。FW更新配信のみ。
- `--builtin-ldn` / `--builtin-delivery` / `--builtin-lcs` /
  `--builtin-protocol`:
  自作実装への切替（検証用、実機未検証）。付けなければ従来経路。

COM 番号はデバイスマネージャーで確認する
（ネイティブ USB 側は「USB シリアル デバイス (COMx)」、
UART 側 CH343 ではない）。

## 安全上の既定値

- 既定は広告のみ。更新の実行・承認は実験範囲外
  （[../docs/gate1-test.md](../docs/gate1-test.md) の安全ルール）。
- prod.keys・FW ダンプ・対象 FW は PC ローカルのみ。
  ログに鍵素材を出さない。
- ESP32 へ渡すのはセッション用 data_key のみで、停止時に消去される。
