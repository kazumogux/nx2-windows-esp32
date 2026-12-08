# app/ — 配布用アプリ試作（GUI）

tkinter製の単一ウィンドウGUI。host/nx2esp をそのまま再利用する。

## 機能

- 起動時にCOMポート自動スキャン。ESP32-S3ネイティブUSB
  （VID:PID 303A:1001）を自動選択、UART側CH343（1A86:55D3）は
  除外して注記表示。複数候補時はドロップダウン、無ければ
  接続案内（ネイティブUSB側に挿す・UARTケーブルは抜く）を表示。
- ファイル／フォルダ選択: prod.keys、Switch 1 FWダンプ、
  Switch 2 23.0.1フォルダ、PC_SERVERフォルダ
  （各自用意。GPL同梱可否は未決定）。
  ニックネーム（既定 PCUpdater）／チャンネル（既定 1）。
- 配信モードはFW更新（23.0.1全体）のみ。exFATのみモードは2026-12-07に削除（旧settingsのmode値はfirmwareにフォールバック）。
- ボタン: ファームウェア検証（dry-run相当）、ESP32へ書き込み
  （esptool、バイナリは firmware_bins/ 参照）、配信開始、停止。
- 配信開始時はまずフォルダ検証（ファイル数／総容量／
  SystemUpdateバージョン／exFAT有無／SHA-256／推定転送時間）を
  行い、結果とCOMポート・ニックネームを開始確認ダイアログに
  表示する。キャンセル時はESP32/Switch 2に何も送らない。
  チェック失敗時は理由を表示して開始不可。
  OK後は--no-manual相当で自動開始。
- ログペイン＋プログレスバー（ファームウェア検証はハッシュ済み
  バイト/ファイル数、ESP32書き込みはesptoolの%をファイルサイズで
  重み付け、配信はnim進捗）。
- キャリアゲーム選択: マリオカート8DX（既定、PC経路で実証済みの
  version 0 / 表示3.0.4）／オデッセイ／BotW／Minecraft／
  Civilization VII／カスタム手入力。BotW・Civ7はtitle_id既知
  （出典はGUI注記）だがversion/表示は未確認でサンプル値入り。
  選択と手入力値はsettings.jsonに保存され、確認ダイアログにも表示。
  CLIは `--carrier {mk8d,odyssey,botw,minecraft,civ7,custom}`。
- 設定ファイル: `%APPDATA%\nx2-esp32-updater\settings.json`
  （通常 `C:\Users\<ユーザー>\AppData\Roaming\nx2-esp32-updater\settings.json`）。
  exeの隣には置かないので、exeの移動・再ビルドでも消えず、
  ビルドでも削除しない（build_windows.batはAppData側に触れない）。
  保存内容は選択パス（prod.keys／Switch 1ダンプ／Switch 2
  ファームウェア／PC_SERVER）、COMポート、ニックネーム、
  チャンネル、キャリアゲームとtitle_id・version・表示
  バージョン、表示言語のみ（鍵データは保存しない）。
  変更のたびに自動保存（400msデバウンス＋終了時）。
  旧形式（exeの隣／appフォルダ）は初回起動時に自動移行。
  リセットはアプリを閉じてこのファイルを削除してから起動。
- ログペインには検証・書き込み・配信・エラーだけ表示。言語判定・
  アイコン・ポート検出などの起動時診断は表示せず、`--debug` 付きで
  起動したときだけ exe と同じフォルダの `app_debug.log` に書く。
- prod.keys・ファームウェアは同梱／ダウンロードしない。

## 試作の実行（開発時）

プロジェクトルートで、venv（IDF venv可）から:

```
pip install -r app\requirements-app.txt
python app\main.py
```

## exe化（Windows）

1. `firmware/` で `idf.py build` し、出力を
   `app/firmware_bins/` へコピー（firmware_bins/README.md参照）。
2. 依存ライブラリを、ビルドに使うPython（IDF venv等）へ入れる。
   cryptographyはPC_SERVERのnx1_keys.pyが実行時にimportするため、
   ビルド環境に無い／specで同梱しないと、exe内で
   `No module named 'cryptography'` になる。

   ```
   C:\Espressif\tools\python\v6.1.1\venv\Scripts\python.exe -m pip install -r app\requirements-app.txt
   ```
3. 同じvenvを有効化して `app\build_windows.bat` を実行 →
   `app\dist\nx2-esp32-updater.exe`（単一ファイル、Python不要）。
   batは冒頭で cryptography / pyserial / esptool / PyInstaller の
   import確認を行い、不足時はpip installコマンドを表示して中断する。
4. 未署名exeのため SmartScreen 警告が出る場合がある。

再ビルド時も上記2〜3をそのまま行う（batが
`PyInstaller --clean` で古いビルドを消してから作り直す）。

## トラブルシュート

- `No module named 'nx1_keys'`:
  PC_SERVERフォルダの指定が違う。AIOフォルダではなく、その中の
  `PC_SERVER` フォルダ自体（nx1_keys.py等が直接入っているフォルダ）
  を指定する。アプリは検証／配信前に中身をチェックし、
  正しそうなサブフォルダがあれば提示する。
- `No module named 'cryptography'`:
  開発実行時は、アプリを起動したPythonへ
  `"<そのPython>" -m pip install cryptography`。
  exe版ではpipでは直らないので、上記手順で再ビルドする。
  起動時に依存不足ダイアログが出る場合はその指示に従う。

## テスト

```
python app\tests\test_port_scan.py
python app\tests\test_confirm_dialog.py
python app\tests\test_app_checks.py
```


## Workflow gating / language / design (2026-12-06)

- Step order is enforced: **Verify firmware → Flash ESP32 → Start
  delivery**. The flash button stays disabled until the Switch 2
  firmware folder check passes for the selected folder (changing
  the folder re-locks it). The delivery button stays disabled
  until flashing succeeds to the selected COM port in this session
  (changing the port re-locks it; flash once per session even if
  the board was already flashed). Status lines under the buttons
  show what is missing.
- Language: Japanese / Spanish / Simplified Chinese UI when the
  Windows UI language matches, English otherwise. Switch anytime
  via the Language menu (日本語 / English / Español / 中文（简体）);
  the choice is saved in `settings.json` (`language`).
  Settings live in `%APPDATA%\nx2-esp32-updater\settings.json`
  (not next to the exe; survives exe moves/rebuilds and builds
  never delete it; a legacy next-to-exe / app-folder file is
  migrated automatically). Stored: selected paths, COM port,
  nickname, channel, carrier + title_id/version/display version,
  and language — no secrets. Saved automatically on any field
  change and on close. To reset, close the app and delete the
  file.
- Design: Windows 11-inspired ttk styling (Segoe UI, light cards,
  accent-blue primary button, step indicators). tkinter/ttk has
  no true rounded corners/acrylic, so this is an approximation;
  no extra dependencies, keeping the exe lean.
- Icon: original handheld-console mark (dark body, blue/red side
  controllers, update arrow on screen; no Nintendo artwork).
  `icon.ico` (16-256 multi-size) is the exe + window icon,
  `icon.png`/`icons/` are PNG versions. Regenerate with
  `python app/tools/make_icon.py` (Pillow, build-time only).
  The ICO uses classic BMP entries (16-128) + PNG 256 for
  PyInstaller/Explorer compatibility. The spec prints the
  absolute icon path/size and fails the build if it is
  missing/invalid; build_windows.bat cleans build/dist first.
  If Explorer still shows the old icon after a rebuild, it is
  the Windows icon cache: rename/copy the exe or run
  `ie4uinit.exe -show`.
- Fonts: Japanese UI uses Yu Gothic UI (fallback Meiryo UI /
  Meiryo) at 11pt, English uses Segoe UI; title 20pt bold; log
  uses Yu Gothic UI (ja) / Consolas (en) at 10pt. Switching
  language switches fonts too. The app opts into Windows DPI
  awareness (`SetProcessDpiAwareness`) before creating the Tk
  root so text does not blur on high-DPI displays.
- Guidance: the start-confirmation dialog and a persistent
  "Steps on the Switch 2" panel show the Switch 2-side steps
  (press Start delivery in the app and OK the confirmation;
  on the Switch 2 HOME Menu select the carrier game icon and
  press the + Button -- do not start the game -- then
  "Software Update" -> "Match Version with Local Users" /
  「ソフトの更新」→「近くの人とバージョンをそろえる」,
  join the nickname group, approve the update on the console,
  do not unplug USB/power during transfer) with the selected carrier
  name and nickname filled in, in ja/en. During delivery the
  panel status advances waiting -> joined (detected from host
  JOIN/nim logs) -> transferring -> done/stopped.

Icon diagnostics: the GUI logs an "Icon: ..." line at startup
(iconphoto/iconbitmap result + paths). build_windows.bat runs
tools/verify_exe_icon.py after PyInstaller and fails if the exe
has no RT_GROUP_ICON resource; if that check passes but Explorer
shows the default icon, it is the Windows icon cache.
