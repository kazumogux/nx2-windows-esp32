# firmware_bins（ESP32書き込み用バイナリ置き場）

アプリの「ESP32へ書き込み」ボタンは、このフォルダの3ファイルを
esptoolで書き込みます。**バイナリはリポジトリ／zipに同梱しません**
（各自ビルドしてここへコピーしてください）。

## コピー元（firmware/ で idf.py build 後）

| コピー先（このフォルダ） | コピー元 |
|---|---|
| `bootloader.bin` | `firmware/build/bootloader/bootloader.bin` |
| `partition-table.bin` | `firmware/build/partition_table/partition-table.bin` |
| `nx2_esp32_radio.bin` | `firmware/build/nx2_esp32_radio.bin` |

## 書き込みアドレス

- `0x0` bootloader.bin
- `0x8000` partition-table.bin
- `0x10000` nx2_esp32_radio.bin

（`idf.py -p COMx flash` と同じ配置。アプリは
`esptool --chip esp32s3 -p <PORT> -b 460800 write_flash ...` を実行）

## 注意

- 書き込み先はネイティブUSB側ポート（VID:PID 303A:1001）。
  UART側（CH343）のケーブルは抜いておくこと。
- 書き込み後はRSTボタンで通常起動する。
- 配布用exeを作る場合は、PyInstaller specがこのフォルダを
  同梱する（build前に3ファイルを置いておくこと）。
