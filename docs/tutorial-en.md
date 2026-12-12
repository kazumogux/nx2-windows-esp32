# Tutorial — NX2 Local Updater (Windows + ESP32-S3)

Detailed step-by-step guide to update a stock Switch 2 to firmware
**23.0.1** offline from a Windows PC, using an ESP32-S3 board as the
Wi-Fi/LDN radio front-end.

This app is a Windows front-end for
[NX2 Local Updater](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
by JmpCallPoo, whose PC method otherwise requires Linux. Many thanks
to JmpCallPoo for the original method and the AIO package.

> **Before you start — honest expectations**
>
> - Transfer takes **about 30 minutes** (~0.37 MiB/s measured).
>   It is slow, but it completes.
> - This app updates the firmware only. It does **not** activate
>   exFAT (microSD Express support). After reaching 23.0.1, exFAT
>   can be activated via kaiHEN (through Civ7) using the
>   `nx2-exfat-installer` from the AIO package.
> - **No warranty.** Firmware updates carry inherent risk.
>   Use at your own risk, and keep the console offline throughout.

## 1. What you need

None of the following are bundled with the app — you supply them all:

- A **Windows PC**
- An **ESP32-S3 board with native USB and 16MB flash** (N16R8;
  tested: Freenove ESP32-S3 MCN16R8). An 8MB-flash board was
  reported not to work. See the README for the supported-board list.
- Your own Switch 1 **`prod.keys`**
- Your own **Switch 1 firmware dump** (17.0.0–23.5.0).
  Use the dump and `prod.keys` from the same console/version set;
  a key-generation mismatch can cause error 2211-0033.
- Your own **Switch 2 23.0.1 firmware folder** — the complete one:
  about **299 `.nca` files / ~770 MB**.
- The **`PC_SERVER` folder from AIO NX2 Local Updater v1.0.1**
  (download the AIO from the
  [GBAtemp thread](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)).
  This app does not include it.
- A **carrier game** on the Switch 2 (Mario Kart 8 Deluxe by
  default; Odyssey / BotW / Minecraft / Civ7 / custom selectable).

A Switch 1 console itself is not needed at runtime — only its
`prod.keys` and firmware dump.

## 2. Prepare the folders (most common mistakes)

Most setup errors come from selecting the wrong folder level.
Check these three points first:

- **`PC_SERVER`:** select the inner `PC_SERVER` folder itself,
  not the AIO folder that contains it.
  Example: `...\AIO_nx2-local-updater_1.0.1\PC_SERVER` ✔,
  `...\AIO_nx2-local-updater_1.0.1` ✘.
- **Switch 2 firmware:** select the folder that directly contains
  the `.nca` files. Since v0.2.7 the app also searches subfolders
  automatically, so selecting a parent folder that wraps the real
  firmware folder works too. If verification says
  `no SystemUpdate meta found`, the folder is wrong or incomplete —
  a complete 23.0.1 folder has about 299 files / ~770 MB.
  A ~324 MB folder, for example, is incomplete.
- **Switch 1 dump:** select the folder containing the Switch 1
  firmware dump files, matching your `prod.keys`.

Never share your `prod.keys` or firmware files with anyone,
including when asking for help.

## 3. Connect the ESP32-S3

1. Connect the board with a USB cable to its **native-USB socket**
   (on two-socket boards this is usually the one near the BOOT
   button — not the UART socket).
2. Leave the UART-side cable unplugged during use; it can interfere.
3. Start the app. The COM port is auto-detected (native USB is
   selected, UART ports are excluded). If no port is found, check
   the socket and cable first.
4. If the app reports a HELLO timeout, press the board's
   **RST (EN)** button, especially right after flashing.

The exe is unsigned, so Windows SmartScreen may warn
(More info → Run anyway).

## 4. Select files and verify

1. Select `prod.keys`, the Switch 1 dump folder, the Switch 2
   23.0.1 folder, and the `PC_SERVER` folder.
   Settings are saved automatically in
   `%APPDATA%\nx2-esp32-updater\settings.json` (paths only,
   no keys), so you only do this once.
2. Choose the carrier game. **Do not edit the preset values to
   match your game version.** For example, if your Mario Kart 8
   Deluxe is version 3.0.1, keep the MK8D preset as-is
   (version 0 / display version 3.0.4) — those are the values
   proven in successful reports. The same applies to the
   `config.ini` values of the original AIO method: leave the
   sample values unchanged.
3. Press **Verify firmware**. Wait for the progress bar to finish;
   verification hashes the firmware files, so it takes a while.
   If it fails, re-check section 2 before anything else.

## 5. Flash the ESP32 (once per session)

Press **Flash ESP32**. This writes the bundled radio firmware to
the board. It is required once per app session for the selected
port, and the delivery button stays disabled until flashing
succeeds.

## 6. Start delivery and join from the Switch 2

1. Make sure the Switch 2 is **offline / in airplane mode**,
   plugged into AC power, and close to the ESP32.
2. Press **Start delivery** in the app and confirm the dialog.
   Nothing is sent to the console before you confirm.
3. On the Switch 2 HOME menu, select the carrier game icon and
   press **+**. **Do not start the game.**
4. Choose **Software Update** → **Match Version with Local Users**.
5. Join the group (`PCUpdater`) and approve the update on the
   console.

## 7. Wait for completion

- Transfer takes about 30 minutes. Do not unplug USB, do not cut
  power, and do not take the console online.
- Even after the transfer reaches 100%, **do not stop the app**.
  The console still needs to finalize the update inside the group;
  the app waits for that and reports delivery complete.
  Stopping at 100% caused error 2211-0517 and rollback in an
  earlier version.
- Success means: the console reboots and **Settings → System**
  shows firmware **23.0.1**. Check the version there, not just
  the app's progress bar.

Each delivery writes a log file
(`%APPDATA%\nx2-esp32-updater\delivery-YYYYMMDD-HHMMSS.log`).
If something fails, attach that log when asking for help —
never your `prod.keys` or firmware files.

## 8. Troubleshooting

- **`no SystemUpdate meta found`:** wrong or incomplete firmware
  folder. See section 2 (complete 23.0.1 ≈ 299 files / ~770 MB).
- **2211-0516 / `nim: meta missing`:** your console may be
  Variation 12 configuration (for example exFAT already
  activated) while the firmware dump is Variation 11.
  This combination cannot succeed — do not keep retrying it.
  See the NX2 thread for the current state of Variation 12 dumps.
- **2211-0525 (stuck update task):** fully power off, hold
  **Volume + and Volume −** while powering on to enter
  Maintenance Mode, then power off again. This has been reported
  to clear the stuck task. Never go online during this.
- **2211-0256 / 2211-0257 (cannot join):** check the carrier
  game and group nickname, rejoin via **+** on the carrier icon
  (do not start the game), move closer to the ESP32, or try
  another Wi-Fi channel (1/6/11) in the app.
- **COM port not found / HELLO timeout:** use the native-USB
  socket, unplug the UART cable, press RST (EN).

## 9. After reaching 23.0.1

- Keep the console offline if you plan to use kaiHEN; updating
  online would move past 23.0.1.
- exFAT (microSD Express) activation is a separate step via
  kaiHEN through Civ7, using the `nx2-exfat-installer` from the
  AIO package.
  The sister tool [CivSetupWizard - ESP32](https://github.com/kazumogux/civsetupwizard-esp32)
  (Windows GUI wizard using the same ESP32-S3) guides you
  through the kaiHEN setup and exFAT activation. Until then, use a FAT32-formatted microSD card;
  do not FAT32-format a microSD Express card.
- Success reports are welcome as replies to the announcement
  posts — they help other users. Please include your starting
  firmware version and carrier game.

## Credits / License

- Based on **NX2 Local Updater AIO** by JmpCallPoo (GPL-2.0;
  `PC_SERVER` is not bundled here and is supplied by you).
- This project's own code is GPL-2.0; see `LICENSE` and
  `docs/license-inventory.md`.
