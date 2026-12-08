# NX2 Local Updater — Windows + ESP32-S3

Update a stock Switch 2 to firmware **23.0.1** offline from a **Windows PC**,
using an **ESP32-S3** board as the Wi-Fi/LDN radio front-end. No Linux,
no Wi-Fi dongle, and no Switch 1 console at runtime.

This is a Windows front-end for [NX2 Local Updater](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
by JmpCallPoo, whose PC method otherwise requires Linux. The ESP32-S3
handles the LDN radio part; the Windows app does the rest.

> **Honest expectations:** transfer takes **about 30 minutes**
> (~0.37 MiB/s measured). It is slow, but it completes. There is
> **no exFAT activation feature** in this app.

## Requirements

You must supply all of the following yourself — **none are bundled**:

- A Windows PC
- An ESP32-S3 board with **native USB** (tested: Freenove ESP32-S3
  MCN16R8, 16MB flash / 8MB PSRAM). Use the native-USB socket, not UART.
- Your own Switch 1 `prod.keys`
- Your own Switch 1 firmware dump (17.0.0-23.5.0)
- Your own Switch 2 23.0.1 firmware folder
- The **`PC_SERVER` folder from
  [AIO NX2 Local Updater v1.0.1](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)**
  — this app does not include it; download the AIO and select its
  `PC_SERVER` folder in the app.
- A carrier game (Mario Kart 8 Deluxe by default; Odyssey / BotW /
  Minecraft / Civ7 / custom selectable — BotW/Civ7 version values
  are unconfirmed)

A Switch 1 console itself is **not** needed at runtime, but its
`prod.keys` and firmware dump are.

## Usage

1. Connect the ESP32-S3 via its native-USB socket. The app auto-detects
   the COM port.
2. Select your `prod.keys`, Switch 1 dump folder, Switch 2 23.0.1
   folder, and the AIO `PC_SERVER` folder. Settings are saved in
   `%APPDATA%\nx2-esp32-updater\settings.json`.
3. **Verify firmware** -> **Flash ESP32** (once per session) ->
   **Start delivery**, and confirm the dialog.
4. On the Switch 2 HOME menu, select the carrier game icon, press
   **+** (do not start the game) -> **Software Update** ->
   **Match Version with Local Users** -> join the group (`PCUpdater`)
   -> approve the update on the console.
5. Wait ~30 minutes. Keep the Switch 2 offline; do not unplug USB
   or power during transfer. The console reboots into 23.0.1.

The GUI starts in Japanese, Spanish, or Simplified Chinese when the
Windows UI language matches (English otherwise), and can be switched
from the Language menu.

## Settings (`settings.json`)

- Location: `%APPDATA%\nx2-esp32-updater\settings.json`
  (typically `C:\Users\<you>\AppData\Roaming\nx2-esp32-updater\settings.json`).
  It is **not** stored next to the exe, so it survives moving the
  exe and rebuilding it; builds never delete it.
- Stored: selected paths (`prod.keys`, Switch 1 dump, Switch 2
  firmware folder, `PC_SERVER` folder), COM port, nickname,
  channel, carrier game and its title_id/version/display version,
  and UI language. No keys or secrets are stored — only paths.
- Saved automatically whenever a field changes (and on close).
- A legacy `settings.json` next to the exe / in the app folder is
  migrated to the AppData location automatically on first start.
- To reset: close the app, delete the file above, and start again.

## Warnings

- **No warranty.** Firmware updates carry inherent risk (brick, data
  loss). Use at your own risk. Not affiliated with Nintendo or the
  NX2 Local Updater author.
- **Variation warning:** consoles with exFAT already activated
  may be Variation 12 configuration, and a Variation 11 firmware
  dump will fail on them with `nim: meta missing` (2211-0516).
  Verified example (2026-12-07): a FW 20.1.1 exFAT-activated
  console given a Variation 11 23.0.1 dump started transferring
  (5% shown) and then failed with 2211-0516. This configuration
  needs a Variation 12 dump; do not keep retrying the same
  combination. See the NX2 thread for the current state.
- Keep the target console offline / in airplane mode throughout.
- The exe is unsigned; Windows SmartScreen may warn
  (More info -> Run anyway).
- ESP32 firmware is built with ESP-IDF v6.1.x (pinned; internal
  Wi-Fi APIs are used).

## Troubleshooting

- **2211-0525 (transfer failed / stuck update task):** fully
  power off the Switch 2, hold **Volume + and Volume −** while
  powering on to enter Maintenance Mode, then power off again;
  this has been reported to clear the stuck update task. Never
  go online during this. Recovery is not guaranteed — if it
  persists or repeats, do not keep retrying blindly.
- **2211-0256 / 2211-0257 (cannot join / cannot communicate
  with the other console):** check the carrier game and group
  nickname, then rejoin via **+** on the carrier icon ->
  Software Update -> Match Version with Local Users (do not
  start the game). Also check distance to the ESP32 and try
  another channel (1/6/11).
- **HELLO timeout (ESP32 not responding):** press the ESP32
  RST (EN) button, especially right after flashing. Keep the
  UART-side cable unplugged during use (it can interfere).
- **COM port not found:** connect via the ESP32-S3
  **native-USB** socket, not the UART socket. The app
  auto-selects native USB and excludes UART ports.
- **`nim: meta missing` (e.g. 2211-0516):** exFAT-activated
  consoles may be Variation 12 configuration, and a Variation 11
  dump will fail on them. Verified example (2026-12-07):
  FW 20.1.1 exFAT-activated console + Variation 11 23.0.1 dump
  started transferring (5% shown), then failed with 2211-0516.
  This configuration needs a Variation 12 dump; do not keep
  retrying the same combination. The console has generally
  been reported to remain usable on its original firmware, but
  that is not guaranteed. Check your dump's variation and see
  the NX2 thread for the current state.

## Building

GitHub Actions builds the ESP32 firmware and the Windows exe
(artifact `nx2-esp32-updater-exe`). Locally: build `firmware/` with
ESP-IDF v6.1.x, copy the three `.bin` files into
`app/firmware_bins/`, then run `app\build_windows.bat`.

## Credits / License

- Based on **NX2 Local Updater AIO** by JmpCallPoo. The AIO's
  `PC_SERVER` (GPL-2.0; not bundled here, user-supplied at runtime)
  provides secret extraction (`nx1_keys.py`) used by the default route.
- This project's own code is licensed under the GNU General Public
  License v2.0 (GPL-2.0); see `LICENSE` and `docs/license-inventory.md`.
- esptool (GPLv2+) is bundled in the exe for ESP32 flashing.

---

## 日本語

Windows PC＋ESP32-S3で、純正Switch 2をFW **23.0.1**へオフライン
ローカル更新するアプリです。LinuxもWi-Fiドングルも、実行時の
Switch 1本体も不要です（ただし自分のprod.keysとSwitch 1ダンプは
必要です）。

- 転送は**約30分**かかります。遅いですが完走します。
- **exFAT有効化機能はありません。**
- prod.keys・Switch 1ダンプ・Switch 2ファームウェア・AIO NX2
  Local Updater v1.0.1の`PC_SERVER`フォルダは同梱されません。
  各自用意してアプリで指定してください。
- 手順：ファームウェア検証→ESP32へ書き込み→配信開始→Switch 2で
  キャリアソフトのアイコンに＋ボタン→ソフトの更新→近くの人と
  バージョンをそろえる→グループ参加→本体で承認。
- 無保証・自己責任です。exFAT有効化済み本体はVariation 12構成
  の可能性があり、Variation 11ダンプでは2211-0516で失敗します
  （実例あり、下記）。本体はオフラインのままにしてください。

- 設定（`settings.json`）は
  `%APPDATA%\nx2-esp32-updater\settings.json` に保存されます
  （exeの隣ではありません）。選択したパス・COMポート・
  ニックネーム・チャンネル・キャリアゲーム・表示言語のみで、
  鍵データは保存しません。変更のたびに自動保存され、exeの
  移動・再ビルドでも消えません（ビルドでも削除しません）。
  旧形式（exeの隣／appフォルダ）のファイルは初回起動時に
  自動で移行されます。リセットしたい場合は、アプリを閉じて
  このファイルを削除してから起動してください。

### トラブルシューティング

- **2211-0525（転送失敗・更新タスクが残った場合）**：
  Switch 2を完全に電源OFFし、音量＋と音量−を押しながら
  電源を入れてメンテナンスモードに入り、そのまま電源OFF
  すると解除できる場合があります（報告例）。その間も
  オンラインにはしないでください。回復は保証されません。
  繰り返す場合は無理に再試行しないでください。
- **2211-0256 / 2211-0257（グループに入れない）**：
  キャリアゲームとグループ名を確認し、＋ボタン→ソフトの
  更新→近くの人とバージョンをそろえる、から入り直して
  ください（ゲームは起動しない）。距離やチャンネル
  （1/6/11）も見直してください。
- **HELLOタイムアウト（ESP32が応答しない）**：
  書き込み直後はRST（EN）ボタンを押してください。
  UART側ケーブルは使用中は抜いておいてください。
- **COMポートが見つからない**：ESP32-S3のnative USB側
  ソケットに接続してください（UART側ではありません）。
- **`nim: meta missing`（2211-0516等）**：exFAT有効化済み本体は
  Variation 12構成の可能性があり、Variation 11ダンプでは
  失敗します。実例（2026-12-07）：FW 20.1.1・exFAT有効化済み
  本体にVariation 11の23.0.1ダンプで配信したところ、転送は
  始まり5%まで表示されましたが2211-0516で失敗しました。
  この構成にはVariation 12ダンプが必要で、同じ組み合わせを
  繰り返し試さないでください。本体は元のFWのまま使える
  場合が多いと報告されていますが、保証はありません。
  ダンプのVariationを確認してください。
