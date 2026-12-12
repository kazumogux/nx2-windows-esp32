# NX2 Local Updater — Windows + ESP32-S3

[English](#nx2-local-updater--windows--esp32-s3) | [日本語](#日本語) | [Español](#español) | [简体中文](#简体中文) | [Português (Brasil)](#português-brasil) | [한국어](#한국어)

Update a stock Switch 2 to firmware **23.0.1** offline from a **Windows PC**,
using an **ESP32-S3** board as the Wi-Fi/LDN radio front-end. No Linux,
no Wi-Fi dongle, and no Switch 1 console at runtime.

This is a Windows front-end for [NX2 Local Updater](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
by JmpCallPoo, whose PC method otherwise requires Linux. The ESP32-S3
handles the LDN radio part; the Windows app does the rest.

> **Honest expectations:** transfer takes **about 30 minutes**
> (~0.37 MiB/s measured). It is slow, but it completes. There is
> **no exFAT activation feature** in this app.
>
> **About exFAT / microSD Express:** This tool does **not** activate
> exFAT (microSD Express support) by itself. Even when delivery
> includes the exFAT package (`has_exfat=1`), activation is not
> guaranteed — verified: a console updated 22.5.0 -> 23.0.1 with
> `has_exfat=1` still had exFAT unactivated afterwards. After
> reaching FW 23.0.1, exFAT can be activated via kaiHEN (through
> Civ7) using the `nx2-exfat-installer` from the AIO package.
> For the kaiHEN setup and exFAT activation after reaching
> 23.0.1, see the sister tool [CivSetupWizard - ESP32](https://github.com/kazumogux/civsetupwizard-esp32)
> (Windows GUI wizard using the same ESP32-S3).

![App screenshot](docs/screenshots/screenshot-en.png)

**Detailed step-by-step tutorial (English): [docs/tutorial-en.md](docs/tutorial-en.md)**

## Requirements

You must supply all of the following yourself — **none are bundled**:

- A Windows PC
- An ESP32-S3 board with **native USB and 16MB flash** (e.g. N16R8;
  tested: Freenove ESP32-S3 MCN16R8, 16MB flash / 8MB PSRAM).
  Use the native-USB socket, not UART. An 8MB-flash board was
  reported not to work (single user report, 2026-12-09) —
  use a 16MB-flash board.
  - **Board condition:** ESP32-S3 + native USB + 16MB flash + 8MB Octal PSRAM (N16R8); the firmware assumes Octal PSRAM.
  - **Tested:** Freenove ESP32-S3 MCN16R8; DevKitC-1-style clone N16R8 board (confirmed by Narciso).
  - **Expected to work by spec (untested):** Espressif ESP32-S3-DevKitC-1 N16R8, DevKitC-1-compatible clone N16R8 boards (Hosyond / Lonely Binary / YD-ESP32-S3, etc.), Arduino Nano ESP32 (16MB/8MB), Seeed XIAO ESP32-S3 Plus (16MB/8MB), LILYGO T-Display-S3 (16MB/8MB).
  - **Not supported:** 8MB flash or less (including Seeed XIAO ESP32S3 / Sense), no PSRAM / Quad PSRAM (N16, N8R2, etc.; N8R2 confirmed not to work), ESP32 (original) / S2 / C3 / C6, Raspberry Pi Pico 2W.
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
   or power during transfer. Even after the transfer reaches 100%,
   wait until the app reports delivery complete and the console
   reboots into 23.0.1 — do not stop the app at 100%.

The GUI starts in Japanese, Spanish, Simplified Chinese, Portuguese, or
Korean when the Windows UI language matches (English otherwise), and
can be switched from the Language menu.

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
- **Delivery log:** each delivery writes a log file named by its
  start datetime, `delivery-YYYYMMDD-HHMMSS.log`, in the same
  folder as `settings.json`
  (`%APPDATA%\nx2-esp32-updater\`). It contains the same lines
  as the GUI log (no key material). If something fails, send
  that file when asking for help.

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

![アプリ画面](docs/screenshots/screenshot-ja.png)

- 転送は**約30分**かかります。遅いですが完走します。
- ESP32-S3は**native USB付き・16MB flash**（例：N16R8、検証済み：
  Freenove ESP32-S3 MCN16R8）のボードが必要です。8MB flashの
  ボードは動作しなかったとの報告があります（2026-12-09、
  ユーザー1件の報告）。16MB flashのボードを使ってください。
  - **ボード条件：** ESP32-S3 + native USB + 16MB flash + 8MB Octal PSRAM（N16R8）。ファームウェアはOctal PSRAM前提です。
  - **動作確認済み：** Freenove ESP32-S3 MCN16R8、DevKitC-1型クローンN16R8ボード（Narcisoさん確認）。
  - **仕様上対応見込み（未検証）：** Espressif ESP32-S3-DevKitC-1 N16R8, DevKitC-1-compatible clone N16R8 boards (Hosyond / Lonely Binary / YD-ESP32-S3, etc.), Arduino Nano ESP32 (16MB/8MB), Seeed XIAO ESP32-S3 Plus (16MB/8MB), LILYGO T-Display-S3 (16MB/8MB)。
  - **非対応：** 8MB flash以下（Seeed XIAO ESP32S3 / Sense含む）、PSRAMなし／Quad PSRAM（N16、N8R2など。N8R2は実例で動作せず）、ESP32無印／S2／C3／C6、Raspberry Pi Pico 2W。
- **exFAT有効化機能はありません。**

> **exFAT／microSD Expressについて：** このツール自体ではexFAT
> （microSD Express対応）は有効化されません。exFATパッケージを
> 含む配信（`has_exfat=1`）でも有効化は保証されません
> （実例：22.5.0→23.0.1を`has_exfat=1`で更新した本体も、更新後は
> exFAT未有効化のままでした）。FW 23.0.1到達後は、kaiHEN
> （Civ7経由）でAIOパッケージの`nx2-exfat-installer`を使って
> 有効化できます。
> 23.0.1到達後のkaiHEN導入とexFAT有効化には、姉妹ツールの
> [CivSetupWizard - ESP32](https://github.com/kazumogux/civsetupwizard-esp32)（同じESP32-S3を使うWindows GUI
> ウィザード）も使えます。
- prod.keys・Switch 1ダンプ・Switch 2ファームウェア・AIO NX2
  Local Updater v1.0.1の`PC_SERVER`フォルダは同梱されません。
  各自用意してアプリで指定してください。
- 手順：ファームウェア検証→ESP32へ書き込み→配信開始→Switch 2で
  キャリアソフトのアイコンに＋ボタン→ソフトの更新→近くの人と
  バージョンをそろえる→グループ参加→本体で承認。転送が100%に
  なっても、アプリが配信完了を表示して本体が再起動するまで
  止めずに待ってください。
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
- **配信ログ**：配信のたびに、開始日時を名前とするログファイル
  `delivery-YYYYMMDD-HHMMSS.log` が、settings.jsonと同じ
  フォルダ（`%APPDATA%\nx2-esp32-updater\`）に作成されます。
  内容はGUIログと同じ行で、鍵データは含まれません。
  失敗したときは、このファイルを送って相談してください。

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

---

## Español

Actualiza una Switch 2 sin modificar al firmware **23.0.1** sin conexión
desde un **PC con Windows**, usando una placa **ESP32-S3** como
front-end de radio Wi-Fi/LDN. Sin Linux, sin adaptador Wi-Fi y sin
consola Switch 1 durante el uso.

Es un front-end para Windows de
[NX2 Local Updater](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
de JmpCallPoo, cuyo método para PC requiere Linux. El ESP32-S3 se
encarga de la parte de radio LDN; la aplicación de Windows hace el resto.

> **Expectativas honestas:** la transferencia tarda **unos 30 minutos**
> (~0,37 MiB/s medidos). Es lenta, pero se completa. Esta aplicación
> **no tiene función de activación de exFAT**.
>
> **Sobre exFAT / microSD Express:** esta herramienta **no** activa
> exFAT (compatibilidad con microSD Express) por sí sola. Aunque la
> entrega incluya el paquete exFAT (`has_exfat=1`), la activación no
> está garantizada: verificado en una consola actualizada de 22.5.0 a
> 23.0.1 con `has_exfat=1`, que siguió con exFAT sin activar. Tras
> llegar al FW 23.0.1, exFAT puede activarse mediante kaiHEN (a
> través de Civ7) con el `nx2-exfat-installer` del paquete AIO.
> Para la instalación de kaiHEN y la activación de exFAT tras
> llegar a 23.0.1, consulta la herramienta hermana
> [CivSetupWizard - ESP32](https://github.com/kazumogux/civsetupwizard-esp32) (asistente GUI para Windows
> que usa el mismo ESP32-S3).

![Captura de pantalla de la aplicación](docs/screenshots/screenshot-es.png)

### Requisitos

Debes aportar todo lo siguiente por tu cuenta; **nada viene incluido**:

- Un PC con Windows
- Una placa ESP32-S3 con **USB nativo y 16 MB de flash** (p. ej.
  N16R8; probada: Freenove ESP32-S3 MCN16R8, 16 MB de flash /
  8 MB de PSRAM). Usa el puerto USB nativo, no el UART. Se ha
  reportado que una placa de 8 MB de flash no funcionó (un solo
  reporte de usuario, 2026-12-09): usa una placa de 16 MB.
  - **Condición de la placa:** ESP32-S3 + USB nativo + 16 MB de flash + 8 MB de PSRAM Octal (N16R8); el firmware supone PSRAM Octal.
  - **Probada:** Freenove ESP32-S3 MCN16R8; placa clon tipo DevKitC-1 N16R8 (confirmada por Narciso).
  - **Compatibles según las especificaciones (sin probar):** Espressif ESP32-S3-DevKitC-1 N16R8, DevKitC-1-compatible clone N16R8 boards (Hosyond / Lonely Binary / YD-ESP32-S3, etc.), Arduino Nano ESP32 (16MB/8MB), Seeed XIAO ESP32-S3 Plus (16MB/8MB), LILYGO T-Display-S3 (16MB/8MB).
  - **No compatibles:** 8 MB de flash o menos (incluidas Seeed XIAO ESP32S3 / Sense), sin PSRAM / PSRAM Quad (N16, N8R2, etc.; N8R2 confirmado que no funciona), ESP32 (original) / S2 / C3 / C6, Raspberry Pi Pico 2W.
- El ejecutable (exe) de esta aplicación (en la Release)
- Tu propio `prod.keys` de Switch 1
- Tu propio volcado (dump) de firmware de Switch 1 (17.0.0-23.5.0)
- Tu propia carpeta de firmware 23.0.1 de Switch 2
- La **carpeta `PC_SERVER` de
  [AIO NX2 Local Updater v1.0.1](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)**
  — esta aplicación no la incluye; descarga el AIO y selecciona su
  carpeta `PC_SERVER` en la aplicación.
- Un juego portador (Mario Kart 8 Deluxe por defecto; Odyssey / BotW /
  Minecraft / Civ7 / personalizado seleccionables — los valores de
  versión de BotW/Civ7 no están confirmados)

La consola Switch 1 en sí **no** es necesaria durante el uso, pero sí
su `prod.keys` y su volcado de firmware.

### Uso

1. Conecta el ESP32-S3 por su puerto USB nativo. La aplicación detecta
   automáticamente el puerto COM.
2. Selecciona tu `prod.keys`, la carpeta del volcado de Switch 1, la
   carpeta 23.0.1 de Switch 2 y la carpeta `PC_SERVER` del AIO. Los
   ajustes se guardan en `%APPDATA%\nx2-esp32-updater\settings.json`.
3. **Verificar firmware** -> **Escribir en el ESP32** (una vez por
   sesión) -> **Iniciar entrega**, y confirma el diálogo.
4. En el menú HOME de la Switch 2, selecciona el icono del juego
   portador, pulsa **+** (no inicies el juego) ->
   **Actualización de software** ->
   **Igualar versión con usuarios cercanos** -> únete al grupo
   (`PCUpdater`) -> aprueba la actualización en la consola.
5. Espera ~30 minutos. Mantén la Switch 2 sin conexión; no desconectes
   el USB ni la alimentación durante la transferencia. Aunque la
   transferencia llegue al 100%, espera hasta que la aplicación
   indique que el envío está completo y la consola se reinicie en
   23.0.1; no detengas la aplicación al llegar al 100%.

La interfaz se inicia en japonés, español o chino simplificado cuando
el idioma de la interfaz de Windows coincide (en inglés en caso
contrario), y se puede cambiar desde el menú de idioma.

### Ajustes (`settings.json`)

- Ubicación: `%APPDATA%\nx2-esp32-updater\settings.json`
  (normalmente `C:\Users\<tú>\AppData\Roaming\nx2-esp32-updater\settings.json`).
  **No** se guarda junto al exe, así que sobrevive al mover o
  recompilar el exe; las compilaciones nunca lo borran.
- Contenido: rutas seleccionadas (`prod.keys`, volcado de Switch 1,
  carpeta de firmware de Switch 2, carpeta `PC_SERVER`), puerto COM,
  apodo, canal, juego portador y su title_id/versión/versión visible,
  e idioma de la interfaz. No se guardan claves ni secretos, solo rutas.
- Se guarda automáticamente cada vez que cambia un campo (y al cerrar).
- Un `settings.json` antiguo junto al exe / en la carpeta de la
  aplicación se migra automáticamente a la ubicación de AppData en el
  primer inicio.
- Para restablecer: cierra la aplicación, borra el archivo anterior y
  vuelve a iniciar.
- **Registro de entrega:** cada entrega escribe un archivo de
  registro con la fecha y hora de inicio,
  `delivery-YYYYMMDD-HHMMSS.log`, en la misma carpeta que
  `settings.json` (`%APPDATA%\nx2-esp32-updater\`). Contiene
  las mismas líneas que el registro de la interfaz (sin material
  de claves). Si algo falla, envía ese archivo al pedir ayuda.

### Advertencias

- **Sin garantía.** Las actualizaciones de firmware conllevan riesgo
  inherente (brick, pérdida de datos). Úsalo bajo tu propio riesgo.
  Sin afiliación con Nintendo ni con el autor de NX2 Local Updater.
- **Advertencia de Variation:** las consolas con exFAT ya activado
  pueden ser de configuración Variation 12, y un volcado de firmware
  Variation 11 fallará en ellas con `nim: meta missing` (2211-0516).
  Ejemplo verificado (2026-12-07): una consola con FW 20.1.1 y exFAT
  activado, al recibir un volcado Variation 11 de 23.0.1, empezó a
  transferir (se mostró 5%) y luego falló con 2211-0516. Esta
  configuración necesita un volcado Variation 12; no sigas reintentando
  la misma combinación. Consulta el hilo de NX2 para el estado actual.
- Mantén la consola de destino sin conexión / en modo avión en todo
  momento.
- El exe no está firmado; Windows SmartScreen puede avisar
  (Más información -> Ejecutar de todas formas).
- El firmware del ESP32 se compila con ESP-IDF v6.1.x (versión fijada;
  se usan API internas de Wi-Fi).

### Solución de problemas

- **2211-0525 (transferencia fallida / tarea de actualización
  atascada):** apaga por completo la Switch 2, mantén pulsados
  **Volumen + y Volumen −** mientras la enciendes para entrar en el
  Modo de mantenimiento, y luego apágala de nuevo; se ha reportado que
  esto limpia la tarea de actualización atascada. Nunca te conectes en
  línea durante esto. La recuperación no está garantizada: si persiste
  o se repite, no sigas reintentando a ciegas.
- **2211-0256 / 2211-0257 (no se puede unir / no se puede comunicar
  con la otra consola):** comprueba el juego portador y el apodo del
  grupo, y vuelve a unirte con **+** sobre el icono del portador ->
  Actualización de software -> Igualar versión con usuarios cercanos
  (no inicies el juego). Comprueba también la distancia al ESP32 y
  prueba otro canal (1/6/11).
- **Tiempo de espera de HELLO (el ESP32 no responde):** pulsa el botón
  RST (EN) del ESP32, sobre todo justo después de escribir el firmware.
  Mantén desconectado el cable del lado UART durante el uso (puede
  interferir).
- **Puerto COM no encontrado:** conecta por el puerto **USB nativo**
  del ESP32-S3, no por el puerto UART. La aplicación selecciona
  automáticamente el USB nativo y excluye los puertos UART.
- **`nim: meta missing` (p. ej. 2211-0516):** las consolas con exFAT
  activado pueden ser de configuración Variation 12, y un volcado
  Variation 11 fallará en ellas. Ejemplo verificado (2026-12-07):
  consola con FW 20.1.1 y exFAT activado + volcado Variation 11 de
  23.0.1 empezó a transferir (se mostró 5%) y luego falló con
  2211-0516. Esta configuración necesita un volcado Variation 12; no
  sigas reintentando la misma combinación. En general se ha reportado
  que la consola sigue siendo usable con su firmware original, pero no
  está garantizado. Comprueba la Variation de tu volcado y consulta el
  hilo de NX2 para el estado actual.

### Compilación

GitHub Actions compila el firmware del ESP32 y el exe de Windows
(artefacto `nx2-esp32-updater-exe`). En local: compila `firmware/` con
ESP-IDF v6.1.x, copia los tres archivos `.bin` en
`app/firmware_bins/` y luego ejecuta `app\build_windows.bat`.

### Créditos / Licencia

- Basado en **NX2 Local Updater AIO** de JmpCallPoo. El `PC_SERVER`
  del AIO (GPL-2.0; no incluido aquí, aportado por el usuario en tiempo
  de ejecución) proporciona la extracción de secretos (`nx1_keys.py`)
  usada por la ruta por defecto.
- El código propio de este proyecto está licenciado bajo la GNU
  General Public License v2.0 (GPL-2.0); consulta `LICENSE` y
  `docs/license-inventory.md`.
- esptool (GPLv2+) viene incluido en el exe para escribir en el ESP32.

---

## 简体中文

通过 **Windows 电脑**，使用 **ESP32-S3** 开发板作为 Wi-Fi/LDN
无线前端，将原版 Switch 2 离线更新到固件 **23.0.1**。无需 Linux，
无需 Wi-Fi 网卡，运行时也无需 Switch 1 主机。

这是 JmpCallPoo 的
[NX2 Local Updater](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
的 Windows 前端，其 PC 方法原本需要 Linux。ESP32-S3 负责 LDN
无线部分，Windows 应用负责其余部分。

> **如实说明：** 传输大约需要 **30 分钟**（实测约 0.37 MiB/s）。
> 虽然慢，但可以完成。本应用**没有 exFAT 激活功能**。
>
> **关于 exFAT / microSD Express：** 本工具本身**不会**激活 exFAT
> （microSD Express 支持）。即使分发中包含 exFAT 包
> （`has_exfat=1`），也不能保证激活——已验证：一台以
> `has_exfat=1` 从 22.5.0 更新到 23.0.1 的主机，更新后 exFAT
> 仍未激活。到达 FW 23.0.1 后，可通过 kaiHEN（经 Civ7）使用
> AIO 包中的 `nx2-exfat-installer` 来激活 exFAT。
> 到达 23.0.1 后进行 kaiHEN 设置和 exFAT 激活时，也可以使用
> 姊妹工具 [CivSetupWizard - ESP32](https://github.com/kazumogux/civsetupwizard-esp32)（使用同一 ESP32-S3
> 的 Windows GUI 向导）。

![应用截图](docs/screenshots/screenshot-zh.png)

### 要求

以下全部需要你自行准备，**均不包含在内**：

- 一台 Windows 电脑
- 一块带**原生 USB 和 16MB flash** 的 ESP32-S3 开发板（例如
  N16R8；已测试：Freenove ESP32-S3 MCN16R8，16MB flash /
  8MB PSRAM）。请使用原生 USB 接口，不要使用 UART 接口。
  据报告 8MB flash 的开发板无法工作（2026-12-09 的单个用户
  报告）——请使用 16MB flash 的开发板。
  - **开发板条件：** ESP32-S3 + 原生 USB + 16MB flash + 8MB Octal PSRAM（N16R8）；固件以 Octal PSRAM 为前提。
  - **已测试：** Freenove ESP32-S3 MCN16R8；DevKitC-1 型克隆 N16R8 开发板（Narciso 确认）。
  - **按规格预计可用（未验证）：** Espressif ESP32-S3-DevKitC-1 N16R8, DevKitC-1-compatible clone N16R8 boards (Hosyond / Lonely Binary / YD-ESP32-S3, etc.), Arduino Nano ESP32 (16MB/8MB), Seeed XIAO ESP32-S3 Plus (16MB/8MB), LILYGO T-Display-S3 (16MB/8MB)。
  - **不支持：** 8MB flash 或更小（包括 Seeed XIAO ESP32S3 / Sense）、无 PSRAM / Quad PSRAM（N16、N8R2 等；N8R2 已确认无法工作）、ESP32（原版）/ S2 / C3 / C6、Raspberry Pi Pico 2W。
- 本应用的 exe（在 Release 中）
- 你自己的 Switch 1 `prod.keys`
- 你自己的 Switch 1 固件转储（17.0.0-23.5.0）
- 你自己的 Switch 2 23.0.1 固件文件夹
- **[AIO NX2 Local Updater v1.0.1](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
  中的 `PC_SERVER` 文件夹** —— 本应用不包含它；请下载 AIO 并在
  应用中选择其中的 `PC_SERVER` 文件夹。
- 一个载体游戏（默认为马里奥卡丁车8 豪华版；可选择 Odyssey /
  BotW / Minecraft / Civ7 / 自定义 —— BotW/Civ7 的版本值尚未确认）

运行时**不需要** Switch 1 主机本身，但需要它的 `prod.keys`
和固件转储。

### 使用方法

1. 通过原生 USB 接口连接 ESP32-S3。应用会自动检测 COM 端口。
2. 选择你的 `prod.keys`、Switch 1 转储文件夹、Switch 2 23.0.1
   文件夹和 AIO 的 `PC_SERVER` 文件夹。设置保存在
   `%APPDATA%\nx2-esp32-updater\settings.json`。
3. **验证固件** -> **写入 ESP32**（每次会话一次）->
   **开始分发**，并确认对话框。
4. 在 Switch 2 的 HOME 菜单中选择载体游戏图标，按 **+**
   （不要启动游戏）-> **软件更新** -> **与附近的用户匹配版本**
   -> 加入群组（`PCUpdater`）-> 在主机上批准更新。
5. 等待约 30 分钟。保持 Switch 2 离线；传输期间不要拔掉 USB
   或断电。即使传输达到 100%，也要等到应用显示发送完成、主机
   重启进入 23.0.1 为止，不要在 100% 时停止应用。

当 Windows 界面语言匹配时，GUI 会以日语、西班牙语或简体中文
启动（否则为英语），也可以从语言菜单切换。

### 设置（`settings.json`）

- 位置：`%APPDATA%\nx2-esp32-updater\settings.json`
  （通常为 `C:\Users\<你>\AppData\Roaming\nx2-esp32-updater\settings.json`）。
  它**不**保存在 exe 旁边，因此移动或重新构建 exe 后仍会保留；
  构建过程也不会删除它。
- 保存内容：所选路径（`prod.keys`、Switch 1 转储、Switch 2
  固件文件夹、`PC_SERVER` 文件夹）、COM 端口、昵称、频道、
  载体游戏及其 title_id/版本/显示版本，以及界面语言。
  不保存任何密钥或秘密——只保存路径。
- 每当字段发生变化时自动保存（关闭时也会保存）。
- 位于 exe 旁边 / 应用文件夹中的旧版 `settings.json` 会在首次
  启动时自动迁移到 AppData 位置。
- 重置方法：关闭应用，删除上述文件，然后重新启动。
- **分发日志：** 每次分发都会在与 `settings.json` 相同的
  文件夹（`%APPDATA%\nx2-esp32-updater\`）中写入一个以
  开始日期时间命名的日志文件
  `delivery-YYYYMMDD-HHMMSS.log`。内容与 GUI 日志相同
  （不含密钥材料）。如果失败，寻求帮助时请发送该文件。

### 警告

- **无保修。** 固件更新存在固有风险（变砖、数据丢失）。
  使用风险自负。与任天堂或 NX2 Local Updater 作者无关。
- **Variation 警告：** 已激活 exFAT 的主机可能是 Variation 12
  配置，Variation 11 固件转储在其上会以
  `nim: meta missing`（2211-0516）失败。已验证的例子
  （2026-12-07）：一台 FW 20.1.1、已激活 exFAT 的主机在接收
  Variation 11 的 23.0.1 转储时开始了传输（显示 5%），随后以
  2211-0516 失败。这种配置需要 Variation 12 转储；不要反复
  重试同一组合。请查看 NX2 帖子了解当前状态。
- 始终保持目标主机离线 / 处于飞行模式。
- exe 未签名；Windows SmartScreen 可能会发出警告
  （更多信息 -> 仍要运行）。
- ESP32 固件使用 ESP-IDF v6.1.x 构建（已固定版本；使用了
  内部 Wi-Fi API）。

### 故障排除

- **2211-0525（传输失败 / 更新任务卡住）：** 将 Switch 2
  完全关机，按住**音量 + 和音量 −**的同时开机进入维护模式，
  然后再次关机；据报告这样可以清除卡住的更新任务。此过程中
  切勿联网。恢复不保证成功——如果问题持续或重复出现，不要
  盲目反复重试。
- **2211-0256 / 2211-0257（无法加入 / 无法与另一台主机通信）：**
  检查载体游戏和群组昵称，然后通过载体图标上的 **+** ->
  软件更新 -> 与附近的用户匹配版本重新加入（不要启动游戏）。
  还请检查与 ESP32 的距离，并尝试其他频道（1/6/11）。
- **HELLO 超时（ESP32 无响应）：** 按下 ESP32 的 RST (EN)
  按钮，尤其是在刚写入固件之后。使用期间保持 UART 侧线缆
  拔下（它可能会造成干扰）。
- **找不到 COM 端口：** 通过 ESP32-S3 的**原生 USB** 接口连接，
  不要使用 UART 接口。应用会自动选择原生 USB 并排除 UART 端口。
- **`nim: meta missing`（例如 2211-0516）：** 已激活 exFAT 的
  主机可能是 Variation 12 配置，Variation 11 转储在其上会失败。
  已验证的例子（2026-12-07）：FW 20.1.1、已激活 exFAT 的主机 +
  Variation 11 的 23.0.1 转储开始了传输（显示 5%），随后以
  2211-0516 失败。这种配置需要 Variation 12 转储；不要反复
  重试同一组合。据报告主机通常仍可使用其原固件，但这不保证。
  请检查你的转储的 Variation，并查看 NX2 帖子了解当前状态。

### 构建

GitHub Actions 会构建 ESP32 固件和 Windows exe
（构件 `nx2-esp32-updater-exe`）。本地构建：使用 ESP-IDF v6.1.x
构建 `firmware/`，将三个 `.bin` 文件复制到
`app/firmware_bins/`，然后运行 `app\build_windows.bat`。

### 鸣谢 / 许可证

- 基于 JmpCallPoo 的 **NX2 Local Updater AIO**。AIO 的
  `PC_SERVER`（GPL-2.0；此处不包含，由用户在运行时提供）
  提供默认路径所用的秘密提取（`nx1_keys.py`）。
- 本项目自有代码采用 GNU General Public License v2.0
  (GPL-2.0) 授权；见 `LICENSE` 和 `docs/license-inventory.md`。
- exe 中包含 esptool (GPLv2+)，用于写入 ESP32。

---

## Português (Brasil)

Atualize um Switch 2 sem modificações para o firmware **23.0.1** offline
a partir de um **PC Windows**, usando uma placa **ESP32-S3** como
front-end de rádio Wi-Fi/LDN. Sem Linux, sem adaptador Wi-Fi e sem
console Switch 1 durante o uso.

Este é um front-end para Windows do [NX2 Local Updater](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
de JmpCallPoo, cujo método pelo PC normalmente exige Linux. O ESP32-S3
cuida da parte de rádio LDN; o aplicativo Windows faz o resto.

> **Expectativas realistas:** a transferência leva **cerca de 30 minutos**
> (~0,37 MiB/s medido). É lenta, mas conclui. **Não há recurso de
> ativação de exFAT** neste aplicativo.
>
> **Sobre exFAT / microSD Express:** esta ferramenta **não** ativa o
> exFAT (suporte a microSD Express) por si só. Mesmo quando o envio
> inclui o pacote exFAT (`has_exfat=1`), a ativação não é garantida —
> verificado: um console atualizado de 22.5.0 -> 23.0.1 com
> `has_exfat=1` continuou com o exFAT não ativado depois. Após
> chegar ao FW 23.0.1, o exFAT pode ser ativado via kaiHEN (pelo
> Civ7) usando o `nx2-exfat-installer` do pacote AIO.
> Para a instalação do kaiHEN e a ativação do exFAT após chegar
> ao 23.0.1, veja a ferramenta irmã [CivSetupWizard - ESP32](https://github.com/kazumogux/civsetupwizard-esp32)
> (assistente GUI para Windows usando o mesmo ESP32-S3).

![Captura de tela do aplicativo](docs/screenshots/screenshot-pt.png)

### Requisitos

Você precisa fornecer tudo o seguinte por conta própria — **nada está incluído**:

- Um PC Windows
- Uma placa ESP32-S3 com **USB nativo e 16MB de flash** (ex.: N16R8;
  testado: Freenove ESP32-S3 MCN16R8, 16MB de flash / 8MB de PSRAM).
  Use o conector USB nativo, não o UART. Foi relatado que uma placa
  com 8MB de flash não funcionou (um único relato de usuário,
  2026-12-09) — use uma placa com 16MB de flash.
  - **Condição da placa:** ESP32-S3 + USB nativo + 16MB de flash + 8MB de PSRAM Octal (N16R8); o firmware pressupõe PSRAM Octal.
  - **Testada:** Freenove ESP32-S3 MCN16R8; placa clone tipo DevKitC-1 N16R8 (confirmada pelo Narciso).
  - **Compatíveis pelas especificações (não testadas):** Espressif ESP32-S3-DevKitC-1 N16R8, DevKitC-1-compatible clone N16R8 boards (Hosyond / Lonely Binary / YD-ESP32-S3, etc.), Arduino Nano ESP32 (16MB/8MB), Seeed XIAO ESP32-S3 Plus (16MB/8MB), LILYGO T-Display-S3 (16MB/8MB).
  - **Não compatíveis:** 8MB de flash ou menos (incluindo Seeed XIAO ESP32S3 / Sense), sem PSRAM / PSRAM Quad (N16, N8R2, etc.; N8R2 confirmado que não funciona), ESP32 (original) / S2 / C3 / C6, Raspberry Pi Pico 2W.
- Seu próprio `prod.keys` do Switch 1
- Seu próprio dump de firmware do Switch 1 (17.0.0-23.5.0)
- Sua própria pasta de firmware 23.0.1 do Switch 2
- A **pasta `PC_SERVER` do
  [AIO NX2 Local Updater v1.0.1](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)**
  — este aplicativo não a inclui; baixe o AIO e selecione a pasta
  `PC_SERVER` dele no aplicativo.
- Um jogo transportador (Mario Kart 8 Deluxe por padrão; Odyssey / BotW /
  Minecraft / Civ7 / personalizado selecionáveis — os valores de versão
  do BotW/Civ7 não estão confirmados)

O console Switch 1 em si **não** é necessário durante o uso, mas o
`prod.keys` e o dump de firmware dele são.

### Uso

1. Conecte o ESP32-S3 pelo conector USB nativo. O aplicativo detecta
   automaticamente a porta COM.
2. Selecione seu `prod.keys`, a pasta do dump do Switch 1, a pasta
   23.0.1 do Switch 2 e a pasta `PC_SERVER` do AIO. As configurações são salvas em
   `%APPDATA%\nx2-esp32-updater\settings.json`.
3. **Verificar firmware** -> **Gravar no ESP32** (uma vez por sessão) ->
   **Iniciar envio** e confirme a caixa de diálogo.
4. No menu HOME do Switch 2, selecione o ícone do jogo transportador, pressione
   **+** (não inicie o jogo) -> **Atualização do programa** ->
   **Igualar a versão com usuários locais** -> entre no grupo (`PCUpdater`)
   -> aprove a atualização no console.
5. Aguarde ~30 minutos. Mantenha o Switch 2 offline; não desconecte o USB
   nem a energia durante a transferência. Mesmo depois que a transferência
   chegar a 100%, aguarde até o aplicativo informar que o envio foi
   concluído e o console reiniciar na 23.0.1 — não pare o aplicativo em 100%.

A interface inicia em japonês, espanhol, chinês simplificado, português
ou coreano quando o idioma da interface do Windows corresponde
(inglês caso contrário) e pode ser alterada pelo menu de idioma.

### Configurações (`settings.json`)

- Local: `%APPDATA%\nx2-esp32-updater\settings.json`
  (normalmente `C:\Users\<você>\AppData\Roaming\nx2-esp32-updater\settings.json`).
  **Não** fica ao lado do exe, então sobrevive à movimentação do
  exe e à recompilação; as compilações nunca o apagam.
- Armazena: caminhos selecionados (`prod.keys`, dump do Switch 1, pasta de
  firmware do Switch 2, pasta `PC_SERVER`), porta COM, apelido,
  canal, jogo transportador e seu title_id/versão/versão exibida,
  e o idioma da interface. Nenhuma chave ou segredo é armazenado — apenas caminhos.
- Salvo automaticamente sempre que um campo muda (e ao fechar).
- Um `settings.json` antigo ao lado do exe / na pasta do aplicativo é
  migrado automaticamente para o local AppData na primeira inicialização.
- Para redefinir: feche o aplicativo, apague o arquivo acima e inicie novamente.
- **Registro do envio:** cada envio grava um arquivo de registro nomeado pela
  data/hora de início, `delivery-YYYYMMDD-HHMMSS.log`, na mesma
  pasta do `settings.json`
  (`%APPDATA%\nx2-esp32-updater\`). Ele contém as mesmas linhas
  do registro da interface (sem material de chaves). Se algo falhar, envie
  esse arquivo ao pedir ajuda.

### Advertências

- **Sem garantia.** Atualizações de firmware envolvem risco inerente (brick, perda de
  dados). Use por sua conta e risco. Sem afiliação com a Nintendo ou com o
  autor do NX2 Local Updater.
- **Aviso sobre Variation:** consoles com exFAT já ativado
  podem ser configuração Variation 12, e um dump de firmware Variation 11
  falhará neles com `nim: meta missing` (2211-0516).
  Exemplo verificado (2026-12-07): um console FW 20.1.1 com exFAT ativado
  que recebeu um dump 23.0.1 Variation 11 começou a transferir
  (5% exibido) e depois falhou com 2211-0516. Essa configuração
  precisa de um dump Variation 12; não fique tentando a mesma
  combinação. Consulte o tópico do NX2 para o estado atual.
- Mantenha o console de destino offline / em modo avião durante todo o processo.
- O exe não é assinado; o Windows SmartScreen pode avisar
  (Mais informações -> Executar assim mesmo).
- O firmware do ESP32 é compilado com ESP-IDF v6.1.x (versão fixa; APIs
  internas de Wi-Fi são usadas).

### Solução de problemas

- **2211-0525 (falha na transferência / tarefa de atualização travada):** desligue
  completamente o Switch 2, segure **Volume + e Volume −** ao
  ligar para entrar no Modo de Manutenção e depois desligue novamente;
  foi relatado que isso limpa a tarefa de atualização travada. Nunca
  fique online durante isso. A recuperação não é garantida — se
  persistir ou se repetir, não fique tentando às cegas.
- **2211-0256 / 2211-0257 (não consegue entrar / não consegue se comunicar
  com o outro console):** verifique o jogo transportador e o apelido do grupo
  e entre novamente pelo **+** no ícone do transportador ->
  Atualização do programa -> Igualar a versão com usuários locais (não
  inicie o jogo). Verifique também a distância até o ESP32 e tente
  outro canal (1/6/11).
- **Tempo limite do HELLO (ESP32 não responde):** pressione o botão
  RST (EN) do ESP32, especialmente logo após a gravação. Mantenha o
  cabo do lado UART desconectado durante o uso (pode interferir).
- **Porta COM não encontrada:** conecte pelo conector **USB nativo** do
  ESP32-S3, não pelo conector UART. O aplicativo
  seleciona automaticamente o USB nativo e exclui as portas UART.
- **`nim: meta missing` (ex.: 2211-0516):** consoles com exFAT ativado
  podem ser configuração Variation 12, e um dump Variation 11
  falhará neles. Exemplo verificado (2026-12-07):
  console FW 20.1.1 com exFAT ativado + dump 23.0.1 Variation 11
  começou a transferir (5% exibido) e depois falhou com 2211-0516.
  Essa configuração precisa de um dump Variation 12; não fique
  tentando a mesma combinação. Foi relatado em geral que o console
  continua utilizável no firmware original, mas isso não é garantido.
  Verifique a Variation do seu dump e consulte o tópico do NX2 para o estado atual.

### Compilação

O GitHub Actions compila o firmware do ESP32 e o exe do Windows
(artefato `nx2-esp32-updater-exe`). Localmente: compile `firmware/` com
ESP-IDF v6.1.x, copie os três arquivos `.bin` para
`app/firmware_bins/` e depois execute `app\build_windows.bat`.

### Créditos / Licença

- Baseado no **NX2 Local Updater AIO** de JmpCallPoo. O
  `PC_SERVER` do AIO (GPL-2.0; não incluído aqui, fornecido pelo usuário em tempo de execução)
  fornece a extração de segredos (`nx1_keys.py`) usada pela rota padrão.
- O código próprio deste projeto é licenciado sob a GNU General Public
  License v2.0 (GPL-2.0); consulte `LICENSE` e `docs/license-inventory.md`.
- O esptool (GPLv2+) está incluído no exe para gravar no ESP32.

## 한국어

개조하지 않은 Switch 2를 **Windows PC**에서 오프라인으로 펌웨어
**23.0.1**로 업데이트합니다. **ESP32-S3** 보드를 Wi-Fi/LDN 무선
프런트엔드로 사용합니다. Linux도, Wi-Fi 동글도, 사용 중 Switch 1
본체도 필요 없습니다.

이 도구는 JmpCallPoo의 [NX2 Local Updater](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)
PC 방식(원래 Linux 필요)을 위한 Windows 프런트엔드입니다.
ESP32-S3가 LDN 무선 부분을 담당하고, 나머지는 Windows 앱이
처리합니다.

> **현실적인 기대치:** 전송에는 **약 30분**이 걸립니다
> (측정값 ~0.37 MiB/s). 느리지만 완료됩니다. 이 앱에는
> **exFAT 활성화 기능이 없습니다**.
>
> **exFAT / microSD Express에 대해:** 이 도구는 자체적으로 exFAT
> (microSD Express 지원)를 활성화하지 **않습니다**. 전송에 exFAT
> 패키지가 포함되어 있어도(`has_exfat=1`) 활성화는 보장되지
> 않습니다 — 확인된 사례: 22.5.0 -> 23.0.1을 `has_exfat=1`로
> 업데이트한 본체도 이후 exFAT가 비활성 상태였습니다. FW 23.0.1에
> 도달한 후에는 kaiHEN(Civ7 경유)에서 AIO 패키지의
> `nx2-exfat-installer`를 사용해 활성화할 수 있습니다.
> 23.0.1 도달 후 kaiHEN 설치와 exFAT 활성화에는 자매 도구
> [CivSetupWizard - ESP32](https://github.com/kazumogux/civsetupwizard-esp32)(같은 ESP32-S3를 사용하는
> Windows GUI 마법사)도 사용할 수 있습니다.

![앱 화면](docs/screenshots/screenshot-ko.png)

### 요구 사항

다음은 모두 직접 준비해야 합니다 — **포함된 것은 없습니다**:

- Windows PC
- **네이티브 USB와 16MB 플래시**를 갖춘 ESP32-S3 보드
  (예: N16R8, 검증됨: Freenove ESP32-S3 MCN16R8,
  16MB 플래시 / 8MB PSRAM). UART가 아닌 네이티브 USB 소켓을
  사용하세요. 8MB 플래시 보드는 동작하지 않았다는 보고가
  있습니다(사용자 1명의 보고, 2026-12-09) — 16MB 플래시
  보드를 사용하세요.
  - **보드 조건:** ESP32-S3 + 네이티브 USB + 16MB 플래시 + 8MB Octal PSRAM(N16R8). 펌웨어는 Octal PSRAM을 전제로 합니다.
  - **검증됨:** Freenove ESP32-S3 MCN16R8, DevKitC-1형 클론 N16R8 보드(Narciso 확인).
  - **사양상 대응 예상(미검증):** Espressif ESP32-S3-DevKitC-1 N16R8, DevKitC-1-compatible clone N16R8 boards (Hosyond / Lonely Binary / YD-ESP32-S3, etc.), Arduino Nano ESP32 (16MB/8MB), Seeed XIAO ESP32-S3 Plus (16MB/8MB), LILYGO T-Display-S3 (16MB/8MB).
  - **미대응:** 8MB 플래시 이하(Seeed XIAO ESP32S3 / Sense 포함), PSRAM 없음/Quad PSRAM(N16, N8R2 등. N8R2는 실례로 동작하지 않음), ESP32(무인)/S2/C3/C6, Raspberry Pi Pico 2W.
- 본인의 Switch 1 `prod.keys`
- 본인의 Switch 1 펌웨어 덤프 (17.0.0-23.5.0)
- 본인의 Switch 2 23.0.1 펌웨어 폴더
- **[AIO NX2 Local Updater v1.0.1](https://gbatemp.net/threads/updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/)의
  `PC_SERVER` 폴더** — 이 앱에는 포함되어 있지 않습니다.
  AIO를 다운로드해 앱에서 그 `PC_SERVER` 폴더를 선택하세요.
- 캐리어 게임 (기본값 마리오 카트 8 디럭스, 오디세이 / BotW /
  Minecraft / Civ7 / 사용자 지정 선택 가능 — BotW/Civ7 버전
  값은 확인되지 않았습니다)

사용 중 Switch 1 본체 자체는 필요 없지만, 그 `prod.keys`와
펌웨어 덤프는 필요합니다.

### 사용 방법

1. ESP32-S3를 네이티브 USB 소켓에 연결합니다. 앱이 COM 포트를
   자동으로 감지합니다.
2. `prod.keys`, Switch 1 덤프 폴더, Switch 2 23.0.1 폴더,
   AIO의 `PC_SERVER` 폴더를 선택합니다. 설정은
   `%APPDATA%\nx2-esp32-updater\settings.json`에 저장됩니다.
3. **펌웨어 검증** -> **ESP32에 쓰기** (세션마다 1회) ->
   **전송 시작**, 확인 대화상자에서 승인합니다.
4. Switch 2 HOME 메뉴에서 캐리어 게임 아이콘을 선택하고
   **+**를 누릅니다 (게임은 시작하지 않음) ->
   **소프트웨어 업데이트** -> **가까운 사람과 버전 맞추기** ->
   그룹(`PCUpdater`)에 참가 -> 본체에서 업데이트를 승인합니다.
5. 약 30분 기다립니다. Switch 2는 오프라인으로 유지하고,
   전송 중 USB나 전원을 뽑지 마세요. 전송이 100%에 도달한
   뒤에도 앱이 전송 완료를 알리고 본체가 23.0.1로 재부팅될
   때까지 기다리세요 — 100%에서 앱을 중지하지 마세요.

GUI는 Windows UI 언어가 일본어, 스페인어, 중국어 간체,
포르투갈어 또는 한국어와 일치하면 해당 언어로 시작하고
(그 외에는 영어), 언어 메뉴에서 변경할 수 있습니다.

### 설정 (`settings.json`)

- 위치: `%APPDATA%\nx2-esp32-updater\settings.json`
  (보통 `C:\Users\<사용자>\AppData\Roaming\nx2-esp32-updater\settings.json`).
  exe 옆이 **아니므로** exe를 옮기거나 다시 빌드해도 유지되며,
  빌드 시 삭제되지 않습니다.
- 저장 항목: 선택한 경로(`prod.keys`, Switch 1 덤프, Switch 2
  펌웨어 폴더, `PC_SERVER` 폴더), COM 포트, 닉네임, 채널,
  캐리어 게임과 그 title_id/version/표시 버전, GUI 언어.
  키나 비밀 정보는 저장되지 않습니다 — 경로만 저장됩니다.
- 항목이 변경될 때마다 (그리고 종료 시) 자동 저장됩니다.
- exe 옆 / 앱 폴더에 있던 기존 `settings.json`은 첫 실행 시
  AppData 위치로 자동 이전됩니다.
- 초기화하려면: 앱을 종료하고 위 파일을 삭제한 뒤 다시
  시작하세요.
- **전송 로그:** 각 전송마다 시작 날짜/시간 이름의 로그 파일
  `delivery-YYYYMMDD-HHMMSS.log`가 `settings.json`과 같은
  폴더(`%APPDATA%\nx2-esp32-updater\`)에 기록됩니다. GUI
  로그와 같은 줄이 들어 있습니다 (키 정보 없음). 문제가
  생기면 도움을 요청할 때 이 파일을 보내세요.

### 경고

- **보증 없음.** 펌웨어 업데이트에는 본질적인 위험(벽돌,
  데이터 손실)이 있습니다. 본인 책임으로 사용하세요.
  Nintendo 및 NX2 Local Updater 제작자와는 무관합니다.
- **Variation 경고:** exFAT가 이미 활성화된 본체는 Variation 12
  구성일 수 있으며, Variation 11 펌웨어 덤프는
  `nim: meta missing` (2211-0516)으로 실패합니다.
  확인된 사례 (2026-12-07): exFAT가 활성화된 FW 20.1.1 본체가
  Variation 11 23.0.1 덤프를 받아 전송이 시작됐지만
  (5% 표시) 이후 2211-0516으로 실패했습니다. 이 구성에는
  Variation 12 덤프가 필요합니다. 같은 조합을 반복 시도하지
  마세요. 현재 상태는 NX2 스레드를 확인하세요.
- 대상 본체는 전 과정 동안 오프라인 / 비행기 모드로
  유지하세요.
- exe는 서명되지 않았으므로 Windows SmartScreen이 경고할 수
  있습니다 (추가 정보 -> 실행).
- ESP32 펌웨어는 ESP-IDF v6.1.x로 빌드됩니다 (버전 고정,
  내부 Wi-Fi API 사용).

### 문제 해결

- **2211-0525 (전송 실패 / 업데이트 작업 멈춤):** Switch 2를
  완전히 끄고, **볼륨 +와 볼륨 −**를 누른 채 전원을 켜
  유지보수 모드로 들어간 뒤 다시 끄세요. 멈춘 업데이트
  작업이 정리됐다는 보고가 있습니다. 이 과정에서는 절대
  온라인으로 연결하지 마세요. 복구는 보장되지 않습니다 —
  지속되거나 반복되면 무작정 재시도하지 마세요.
- **2211-0256 / 2211-0257 (참가 불가 / 상대 본체와 통신
  불가):** 캐리어 게임과 그룹 닉네임을 확인하고, 캐리어
  아이콘에서 **+** -> 소프트웨어 업데이트 -> 가까운 사람과
  버전 맞추기로 다시 참가하세요 (게임은 시작하지 않음).
  ESP32와의 거리도 확인하고 다른 채널(1/6/11)을
  시도해 보세요.
- **HELLO 시간 초과 (ESP32 응답 없음):** ESP32의 RST (EN)
  버튼을 누르세요. 특히 쓰기 직후에 그렇습니다. 사용 중에는
  UART 쪽 케이블을 뽑아 두세요 (간섭할 수 있습니다).
- **COM 포트를 찾을 수 없음:** UART 소켓이 아닌 ESP32-S3의
  **네이티브 USB** 소켓으로 연결하세요. 앱은 네이티브 USB를
  자동 선택하고 UART 포트는 제외합니다.
- **`nim: meta missing` (예: 2211-0516):** exFAT가 활성화된
  본체는 Variation 12 구성일 수 있으며, Variation 11 덤프는
  실패합니다. 확인된 사례 (2026-12-07): exFAT 활성화된
  FW 20.1.1 본체 + Variation 11 23.0.1 덤프에서 전송이
  시작됐지만 이후 2211-0516으로 실패했습니다. 이 구성에는
  Variation 12 덤프가 필요합니다. 같은 조합을 반복 시도하지
  마세요. 일반적으로 본체는 원래 펌웨어로 계속 사용할 수
  있다고 보고됐지만 보장되지는 않습니다. 덤프의 Variation을
  확인하고 현재 상태는 NX2 스레드를 참고하세요.

### 빌드

GitHub Actions가 ESP32 펌웨어와 Windows exe를 빌드합니다
(아티팩트 `nx2-esp32-updater-exe`). 로컬에서는 ESP-IDF
v6.1.x로 `firmware/`를 빌드하고 `.bin` 파일 3개를
`app/firmware_bins/`에 복사한 뒤 `app\build_windows.bat`을
실행하세요.

### 크레딧 / 라이선스

- JmpCallPoo의 **NX2 Local Updater AIO**를 기반으로 합니다.
  AIO의 `PC_SERVER`(GPL-2.0, 여기에는 포함되지 않으며 실행
  시 사용자가 제공)가 기본 경로에서 사용하는 비밀 정보
  추출(`nx1_keys.py`)을 제공합니다.
- 이 프로젝트 자체 코드는 GNU General Public License v2.0
  (GPL-2.0)으로 라이선스됩니다. `LICENSE`와
  `docs/license-inventory.md`를 참고하세요.
- esptool(GPLv2+)이 ESP32 쓰기를 위해 exe에 포함되어
  있습니다.
