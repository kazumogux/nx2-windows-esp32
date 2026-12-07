# ESP32-S3 無線フロントエンド ファームウェア

Windows ホストと USB CDC で接続し、LDN 広告送出・SoftAP・
静的 CCMP 鍵・TCP 終端を担う。設計は
[../docs/architecture.md](../docs/architecture.md) 参照。

## 構成

```
firmware/
├── CMakeLists.txt          ESP-IDF プロジェクト（バージョン固定予定）
├── sdkconfig.defaults      ESP32-S3 / 16MB flash / 8MB PSRAM / lwIP 設定
└── main/
    ├── app_main.c          コマンドディスパッチ
    ├── proto.{c,h}         COBS+CRC32 フレーミング（ホスト単体テスト済み）
    ├── usb_link.{c,h}      USB Serial/JTAG CDC リンク
    ├── radio_ap.{c,h}      SoftAP＋広告周期送出＋生送信／Ethernet送信
    ├── promisc.{c,h}       ToDS=0 ARP 等の狭い promiscuous 捕捉
    ├── static_key.{c,h}    静的 CCMP 鍵インストール（内部 API、自前実装）
    └── tcp_relay.{c,h}     lwIP TCP 終端＋USB ストリーム中継
```

## ビルド・書き込み手順（ESP-IDF 導入前提）

この環境には ESP-IDF が無いため、コンパイル確認は未実施
（proto.c のみホスト gcc で単体テスト済み）。
Windows PC 側で以下を行う。

1. ESP-IDF を導入する（公式インストーラ、バージョンは開発開始時に
   固定して CMakeLists.txt のチェックを有効化すること。
   内部 Wi-Fi API の ABI がバージョンで変わり得るため）。
2. ボードを**ネイティブ USB 側ソケット**（BOOT ボタン側）で接続する。
   UART 側（CH343）へ書き込むと無線ファームウェアが応答しない。
3. ビルドと書き込み:

   ```
   idf.py set-target esp32s3
   idf.py build
   idf.py -p COM10 flash
   ```

   COM 番号はデバイスマネージャーで確認する
   （ネイティブ側は「USB シリアル デバイス (COMx)」）。
4. 書き込み後はホストアプリ（../host/）から HELLO が通ることを
   確認する。シリアルモニタ（idf.py monitor）は USB CDC の
   フレーミングと競合するため、通常は使わない。デバッグログは
   EVT_LOG 経由でホスト側に表示される設計。
   開発初期に生ログが見たい場合は、コンソールを UART 側へ
   切り替える sdkconfig を一時的に使うこと。

## 注意

- ファームウェアに秘密情報は含めない。data_key はホストから
  セッションごとに受け取り RAM のみに置く。
- 静的鍵まわり（static_key.c）は第二関門の作業。
  第一関門（広告表示）は radio_ap + usb_link + proto で成立する。
