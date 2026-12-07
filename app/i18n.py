"""UI strings (ja/en) and system-language detection for the app.

Startup language: saved setting if present, else Japanese when the
Windows UI language is Japanese, English otherwise. The Language
menu can switch at runtime; the choice is persisted in settings.json.
"""

from __future__ import annotations

import locale
import sys

STRINGS = {
    "ja": {
        "title": "NX2 Local Updater Windows + ESP32-S3",
        "subtitle": "Windows PC + ESP32-S3 で Switch 2 をローカル更新（23.0.1）",
        "menu_language": "言語",
        "step1": "1. ファームウェア検証",
        "step2": "2. ESP32へ書き込み",
        "step3": "3. 配信開始",
        "card_device": "デバイス",
        "card_files": "ファイル / フォルダ",
        "card_actions": "実行",
        "card_log": "ログ",
        "card_guide": "Switch 2側の操作手順",
        "port": "ESP32 COMポート",
        "rescan": "再スキャン",
        "prod_keys": "prod.keys（Switch 1）",
        "nx1_fw": "Switch 1 FWダンプフォルダ",
        "nx2_fw_dir": "Switch 2 23.0.1フォルダ",
        "pc_server_dir": "PC_SERVERフォルダ",
        "browse": "参照…",
        "note_pc_server": "【重要】このアプリにPC_SERVERは含まれていません。AIO NX2 Local Updater v1.0.1を入手し、その中のPC_SERVERフォルダを指定してください。\nprod.keys・Switch 1ダンプ・Switch 2ファームウェアも各自用意が必要です（同梱されません）。",
        "nickname": "ニックネーム",
        "carrier": "キャリアゲーム",
        "carrier_mk8d": "マリオカート8 デラックス",
        "carrier_odyssey": "スーパーマリオ オデッセイ",
        "carrier_botw": "ゼルダの伝説 ブレス オブ ザ ワイルド",
        "carrier_minecraft": "Minecraft",
        "carrier_civ7": "Civilization VII",
        "carrier_custom": "カスタム（手入力）",
        "carrier_tid": "title_id",
        "carrier_app_version": "version",
        "carrier_display_version": "表示バージョン",
        "carrier_note_confirmed": "既知プリセット（NX2成功報告のconfig.ini値）。マリカはPC経路で実証済みの version 0 / 3.0.4 を使用。",
        "carrier_note_unconfirmed": "title_idは既知（出典: {source}）ですが、version/表示バージョンはNX2で未確認です。サンプル値が入っているので、必要なら手入力で修正してください。",
        "carrier_note_custom": "title_id / version / 表示バージョンを手入力してください（例: 0x0100152000022000 / 0x40000 / 4.0.1）。",
        "carrier_invalid_title": "キャリア設定が不正です",
        "carrier_invalid": "キャリア設定を確認してください:\n{msg}",
        "channel": "チャンネル",
        "validate": "ファームウェア検証",
        "flash": "ESP32へ書き込み",
        "start": "配信開始",
        "stop": "停止",
        "status_fw_ng": "● 未検証：先にファームウェア検証を行ってください",
        "status_fw_ok": "● 検証OK：ESP32へ書き込めます",
        "status_flash_ng": "● 未書き込み：配信前にESP32へ書き込んでください。\n（セッションごとに1回必要）",
        "status_flash_ok": "● 書き込み完了：配信を開始できます",
        "pick_prod_keys": "prod.keysを選択",
        "pick_folder": "フォルダを選択",
        "all_files": "すべて",
        "delivering": "配信中… {pct}%",
        "delivering_rate": "配信中… {pct}% ({mib} MiB, {rate} MiB/s, 残り約{eta}分)",
        "verifying_pct": "ファームウェア検証中… {pct}%（{done}/{total}ファイル）",
        "verifying_done": "検証完了 100%",
        "verify_failed_label": "検証失敗",
        "flashing": "ESP32へ書き込み中…",
        "flashing_pct": "ESP32へ書き込み中… {pct}%",
        "flash_done_label": "書き込み完了 100%",
        "flash_failed_label": "書き込み失敗",
        "deps_missing_title": "依存ライブラリが不足しています",
        "deps_missing_log": "依存ライブラリ不足: {pkgs}",
        "port_scan_failed": "ポートスキャン失敗: {e}（pyserialを確認）",
        "uart_excluded": "（UART側CH343 {names} は除外。実験中はUARTケーブルを抜いてください）",
        "preflight_failed_title": "事前チェックに失敗しました",
        "preflight_ng": "事前チェックNG:\n{msg}",
        "missing_input_title": "未入力",
        "validate_missing": "PC_SERVERフォルダと23.0.1フォルダを指定してください。",
        "validate_ok": "検証OK: ファームウェアフォルダは正しい形式です。",
        "validate_ng": "検証NG:\n{msg}",
        "validate_failed_title": "ファームウェア検証に失敗しました",
        "validate_failed_body": "検証に失敗しました。\n\n{msg}",
        "port_not_selected_title": "ポート未選択",
        "port_not_selected": "ESP32-S3のCOMポートが選択されていません。",
        "flash_bins_missing_title": "ファームウェアがありません",
        "flash_bins_missing": "app/firmware_bins/ に次のファイルがありません:\n{missing}\n\nfirmware/build/ の出力（bootloader/bootloader.bin、partition_table/partition-table.bin、nx2_esp32_radio.bin）をコピーしてください。詳細は firmware_bins/README.md を参照。",
        "flash_confirm_title": "書き込み確認",
        "flash_confirm": "{port} のESP32-S3へファームウェアを書き込みます。\nUART側ケーブルは抜いてありますか？",
        "flash_done": "書き込み完了。RSTボタンで通常起動してください。",
        "flash_done_title": "書き込み完了",
        "flash_done_dialog": "ESP32への書き込みが完了しました。\n\n自動リセットを試行しましたが、確実のため基板のRST（EN）ボタンを押して通常起動し、数秒待ってから配信開始してください。\n（書き込み直後はダウンロードモードのままで、配信開始時にHELLOがタイムアウトすることがあります）",
        "flash_auto_reset": "自動リセット試行: {result}",
        "hello_failed_title": "ESP32に応答がありません",
        "hello_failed_rst": "ESP32のHELLOに応答がありませんでした（リトライ済み）。\n\n基板のRST（EN）ボタンを押して通常起動し、数秒待ってからもう一度配信開始してください。UART側ケーブルは抜いたままにしてください。",
        "flash_failed": "書き込み失敗（終了コード {rc}）。BOOTボタンを押しながらRSTでダウンロードモードに入れて再試行してください。",
        "esptool_start_failed": "esptool起動失敗: {e}（pip install esptool を確認）",
        "esptool_not_bundled": "esptoolが同梱されていません: {e}。再ビルドが必要です（app/build_windows.bat）。",
        "esptool_error": "esptoolエラー: {e}",
        "start_missing": "ポート・prod.keys・Switch 1ダンプ・23.0.1フォルダ・PC_SERVERフォルダをすべて指定してください。",
        "checking": "ファームウェアをチェック中…",
        "precheck_log": "配信前チェック中（フォルダ検証のみ、ESP32/Switch 2には何も送っていません）…",
        "precheck_ng": "配信前チェックNG:\n{msg}",
        "precheck_failed_label": "チェック失敗（配信は開始しません）",
        "precheck_failed_title": "ファームウェアチェック失敗",
        "precheck_failed_body": "チェックに失敗したため配信を開始できません。\n\n理由: {reason}\n\nESP32/Switch 2には何も送信していません。",
        "start_confirm_title": "配信開始の確認",
        "cancelled_log": "配信開始をキャンセルしました。ESP32/Switch 2には何も送信していません。",
        "cancelled_label": "キャンセルしました。",
        "preparing": "配信準備中…",
        "waiting_join": "配信待機中: Switch 2で「{nickname}」を選んでJoinしてください。",
        "guide_steps": (
            "1. アプリで「配信開始」を押し、確認ダイアログでOKする\n"
            "2. Switch 2のHOMEメニューで「{carrier}」のアイコンを選び、+ボタンを押す（ゲームは起動しない）\n"
            "3. 「ソフトの更新」→「近くの人とバージョンをそろえる」を選ぶ\n"
            "4. グループ「{nickname}」を選んで入る\n"
            "5. 更新確認が出たらSwitch 2本体で承認する\n"
            "6. 転送中はUSBケーブルと電源を切らない（Switch 2はオンラインにしない）"
        ),
        "guide_status_idle": "配信開始を押すと、ここにSwitch 2側の操作手順が表示されます。",
        "guide_status_waiting": "● 配信待機中 — 下の手順でSwitch 2からグループに入ってください。",
        "guide_status_joined": "● Switch 2がグループに入りました — 更新確認が出たら本体で承認してください。",
        "guide_status_transferring": "● 転送中 — USBケーブルと電源を切らないでください。",
        "guide_status_done": "● 配信完了 — Switch 2側の表示を確認してください。",
        "guide_status_stopped": "● 停止しました。",
        "stats_failed": "統計取得失敗: {e}",
        "delivery_error": "配信エラー:\n{msg}",
        "delivery_done": "配信完了。Switch 2側の表示を確認してください。",
        "stopped": "停止しました。",
        "stop_requested": "停止要求を受け付けました…",
        "confirm_body": (
            "Switch 2ファームウェア チェック結果\n"
            "・フォルダ: {fw_dir}\n"
            "・ファイル数: {file_count}（メタ {meta_count}）\n"
            "・総容量: {total_mib:.1f} MiB\n"
            "・SystemUpdateバージョン: 0x{ver:08x}\n"
            "・配信モード: {mode_line}\n"
            "・exFAT: {exfat}\n"
            "・SHA-256検証: OK（配信対象ファイル一致）\n"
            "・推定転送時間: {eta}\n"
            "・COMポート: {port}\n"
            "・ニックネーム: {nickname}\n"
            "・チャンネル: {channel}\n"
            "・キャリア: {carrier}（title_id {carrier_tid} / version {carrier_app_version} / {carrier_display_version}）\n\n"
            "・Switch 2はオンラインにしないでください\n"
            "・転送中はUSBケーブルを抜かないでください\n"
            "・更新の承認はSwitch 2本体で行います\n\n"
            "【開始後のSwitch 2側の操作】\n"
            "1. アプリで「配信開始」を押し、この確認ダイアログでOKする\n"
            "2. Switch 2のHOMEメニューで「{carrier}」のアイコンを選び、+ボタンを押す（ゲームは起動しない）\n"
            "3. 「ソフトの更新」→「近くの人とバージョンをそろえる」を選ぶ\n"
            "4. グループ「{nickname}」を選んで入る\n"
            "5. 更新確認が出たらSwitch 2本体で承認する\n"
            "6. 転送中はUSBケーブルと電源を切らない\n\n"
            "配信を開始しますか？\n"
            "（キャンセルした場合、ESP32/Switch 2には何も送りません）"
        ),
        "confirm_mode_firmware": "FW更新（23.0.1 全体）",
        "eta_range": "{lo:.0f}〜{hi:.0f}分",
        "port_detected": "ESP32-S3（ネイティブUSB）を検出: {device}",
        "port_multiple": "ESP32-S3が複数見つかりました。使うポートを選んでください: {names}",
        "port_not_found": "ESP32-S3が見つかりません。ネイティブUSB側のUSB-Cソケット（BOOT/IO0側）にケーブルを挿し、UART側のケーブルは抜いてから再スキャンしてください。",
        "port_uart_only": "（UART側CH343 {names} は検出されていますが、そちらは使えません）",
        "deps_missing_frozen": "必要なライブラリが不足しています: {pkgs}\n\nexeに同梱されているはずのライブラリが見つかりません。exeを再ビルドしてください（app/build_windows.bat）。",
        "deps_missing_dev": "必要なライブラリが不足しています: {pkgs}\n\nこのアプリを起動したPythonにインストールしてください。PowerShellで次を実行し、アプリを再起動してください:\n\n    \"{exe}\" -m pip install {pkgs_space}\n\n※ 別のPython（システムPython等）にインストールしても反映されません。上のコマンドのPythonが、いまアプリを動かしているPythonです。",
        "pc_server_not_found": "PC_SERVERフォルダが見つかりません: {path}\nAIOパッケージ内の PC_SERVER フォルダを指定してください。",
        "pc_server_incomplete": "PC_SERVERフォルダの中身が不足しています。\n指定されたフォルダ: {path}\n見つからないファイル: {missing}\n\nAIOフォルダそのものではなく、その中にある PC_SERVER フォルダ自体を指定してください（例: ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER）。",
        "pc_server_nested_hint": "\n\nこのフォルダが正しそうです: {path}",
        "pc_module_failed": "PC_SERVERのモジュール {name}.py が読み込めませんでした（{e}）。\nPC_SERVERフォルダの指定が正しいか確認してください（AIOフォルダではなく、その中の PC_SERVER フォルダ自体、例: ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER）。",
        "module_not_found": "モジュールが見つかりません: {e}\n依存ライブラリをインストールして再起動してください:\n    \"{exe}\" -m pip install pyserial cryptography",
        "file_not_found": "ファイルが見つかりません: {path}\n指定したパスが正しいか確認してください。",
        "access_denied": "アクセスできません: {path}\nファイルが他のアプリで開かれていないか、読み取り権限があるか確認してください。",
        "esptool_run": "esptool実行: {args}",
        "exfat_yes": "あり",
        "exfat_no": "なし",
    },
    "en": {
        "title": "NX2 Local Updater Windows + ESP32-S3",
        "subtitle": "Locally update Switch 2 from a Windows PC + ESP32-S3 (23.0.1)",
        "menu_language": "Language",
        "step1": "1. Verify firmware",
        "step2": "2. Flash ESP32",
        "step3": "3. Start delivery",
        "card_device": "Device",
        "card_files": "Files / folders",
        "card_actions": "Actions",
        "card_log": "Log",
        "card_guide": "Steps on the Switch 2",
        "port": "ESP32 COM port",
        "rescan": "Rescan",
        "prod_keys": "prod.keys (Switch 1)",
        "nx1_fw": "Switch 1 FW dump folder",
        "nx2_fw_dir": "Switch 2 23.0.1 folder",
        "pc_server_dir": "PC_SERVER folder",
        "browse": "Browse…",
        "note_pc_server": "[Important] PC_SERVER is not included in this app. Get AIO NX2 Local Updater v1.0.1 and select the PC_SERVER folder inside it.\nYou must also supply your own prod.keys, Switch 1 dump, and Switch 2 firmware (none are bundled).",
        "nickname": "Nickname",
        "carrier": "Carrier game",
        "carrier_mk8d": "Mario Kart 8 Deluxe",
        "carrier_odyssey": "Super Mario Odyssey",
        "carrier_botw": "The Legend of Zelda: Breath of the Wild",
        "carrier_minecraft": "Minecraft",
        "carrier_civ7": "Civilization VII",
        "carrier_custom": "Custom (manual)",
        "carrier_tid": "title_id",
        "carrier_app_version": "version",
        "carrier_display_version": "Display version",
        "carrier_note_confirmed": "Known preset (config.ini values from NX2 success reports). MK8D uses the PC-route-proven version 0 / 3.0.4.",
        "carrier_note_unconfirmed": "title_id is known (source: {source}), but version/display version are unconfirmed for NX2. Sample values are prefilled; edit manually if needed.",
        "carrier_note_custom": "Enter title_id / version / display version manually (e.g. 0x0100152000022000 / 0x40000 / 4.0.1).",
        "carrier_invalid_title": "Invalid carrier settings",
        "carrier_invalid": "Check the carrier settings:\n{msg}",
        "channel": "Channel",
        "validate": "Verify firmware",
        "flash": "Flash ESP32",
        "start": "Start delivery",
        "stop": "Stop",
        "status_fw_ng": "● Not verified: verify the firmware first",
        "status_fw_ok": "● Verified: you can flash the ESP32",
        "status_flash_ng": "● Not flashed: flash the ESP32 before delivery.\n(once per session, even if already flashed)",
        "status_flash_ok": "● Flash complete: ready to start delivery",
        "pick_prod_keys": "Select prod.keys",
        "pick_folder": "Select folder",
        "all_files": "All files",
        "delivering": "Delivering… {pct}%",
        "delivering_rate": "Delivering… {pct}% ({mib} MiB, {rate} MiB/s, ~{eta} min left)",
        "verifying_pct": "Verifying firmware… {pct}% ({done}/{total} files)",
        "verifying_done": "Verification complete 100%",
        "verify_failed_label": "Verification failed",
        "flashing": "Flashing ESP32…",
        "flashing_pct": "Flashing ESP32… {pct}%",
        "flash_done_label": "Flash complete 100%",
        "flash_failed_label": "Flash failed",
        "deps_missing_title": "Missing dependencies",
        "deps_missing_log": "Missing dependencies: {pkgs}",
        "port_scan_failed": "Port scan failed: {e} (check pyserial)",
        "uart_excluded": "(UART CH343 {names} excluded. Unplug the UART cable during experiments.)",
        "preflight_failed_title": "Pre-check failed",
        "preflight_ng": "Pre-check failed:\n{msg}",
        "missing_input_title": "Missing input",
        "validate_missing": "Select the PC_SERVER folder and the 23.0.1 folder.",
        "validate_ok": "Verification OK: the firmware folder is valid.",
        "validate_ng": "Verification failed:\n{msg}",
        "validate_failed_title": "Firmware verification failed",
        "validate_failed_body": "Verification failed.\n\n{msg}",
        "port_not_selected_title": "No port selected",
        "port_not_selected": "No ESP32-S3 COM port is selected.",
        "flash_bins_missing_title": "Firmware binaries missing",
        "flash_bins_missing": "These files are missing from app/firmware_bins/:\n{missing}\n\nCopy the firmware/build/ outputs (bootloader/bootloader.bin, partition_table/partition-table.bin, nx2_esp32_radio.bin). See firmware_bins/README.md.",
        "flash_confirm_title": "Confirm flashing",
        "flash_confirm": "Flash firmware to the ESP32-S3 on {port}.\nIs the UART cable unplugged?",
        "flash_done": "Flash complete. Press RST for normal boot.",
        "flash_done_title": "Flash complete",
        "flash_done_dialog": "ESP32 flashing is complete.\n\nAn auto-reset was attempted, but to be sure, press the RST (EN) button on the board for normal boot and wait a few seconds before starting delivery.\n(Right after flashing the board may still be in download mode and HELLO can time out.)",
        "flash_auto_reset": "Auto-reset attempt: {result}",
        "hello_failed_title": "ESP32 not responding",
        "hello_failed_rst": "The ESP32 did not answer HELLO (retries exhausted).\n\nPress the RST (EN) button on the board for normal boot, wait a few seconds, then start delivery again. Keep the UART-side cable unplugged.",
        "flash_failed": "Flash failed (exit code {rc}). Hold BOOT, press RST to enter download mode, and retry.",
        "esptool_start_failed": "Could not start esptool: {e} (check pip install esptool)",
        "esptool_not_bundled": "esptool is not bundled: {e}. Rebuild required (app/build_windows.bat).",
        "esptool_error": "esptool error: {e}",
        "start_missing": "Select the port, prod.keys, Switch 1 dump, 23.0.1 folder, and PC_SERVER folder.",
        "checking": "Checking firmware…",
        "precheck_log": "Pre-delivery check (folder validation only; nothing sent to ESP32/Switch 2)…",
        "precheck_ng": "Pre-delivery check failed:\n{msg}",
        "precheck_failed_label": "Check failed (delivery not started)",
        "precheck_failed_title": "Firmware check failed",
        "precheck_failed_body": "Delivery cannot start because the check failed.\n\nReason: {reason}\n\nNothing was sent to the ESP32/Switch 2.",
        "start_confirm_title": "Confirm delivery start",
        "cancelled_log": "Delivery cancelled. Nothing was sent to the ESP32/Switch 2.",
        "cancelled_label": "Cancelled.",
        "preparing": "Preparing delivery…",
        "waiting_join": "Waiting: select \"{nickname}\" on the Switch 2 and join.",
        "guide_steps": (
            "1. In this app, press \"Start delivery\" and click OK in the confirmation dialog\n"
            "2. On the Switch 2 HOME Menu, select the \"{carrier}\" icon and press the + Button (do not start the game)\n"
            "3. Choose \"Software Update\" -> \"Match Version with Local Users\"\n"
            "4. Select the group \"{nickname}\" and join it\n"
            "5. When the update prompt appears, approve it on the Switch 2\n"
            "6. During transfer, do not unplug USB or power (keep the Switch 2 offline)"
        ),
        "guide_status_idle": "Press Start delivery and the Switch 2 steps will be shown here.",
        "guide_status_waiting": "● Waiting — join the group from the Switch 2 using the steps below.",
        "guide_status_joined": "● Switch 2 joined the group — approve the update prompt on the console.",
        "guide_status_transferring": "● Transferring — do not unplug USB or power.",
        "guide_status_done": "● Delivery complete — check the Switch 2 screen.",
        "guide_status_stopped": "● Stopped.",
        "stats_failed": "Stats failed: {e}",
        "delivery_error": "Delivery error:\n{msg}",
        "delivery_done": "Delivery complete. Check the Switch 2 screen.",
        "stopped": "Stopped.",
        "stop_requested": "Stop requested…",
        "confirm_body": (
            "Switch 2 firmware check results\n"
            "- Folder: {fw_dir}\n"
            "- Files: {file_count} (metas {meta_count})\n"
            "- Total size: {total_mib:.1f} MiB\n"
            "- SystemUpdate version: 0x{ver:08x}\n"
            "- Delivery mode: {mode_line}\n"
            "- exFAT: {exfat}\n"
            "- SHA-256 verification: OK (served files match)\n"
            "- Estimated transfer time: {eta}\n"
            "- COM port: {port}\n"
            "- Nickname: {nickname}\n"
            "- Channel: {channel}\n"
            "- Carrier: {carrier} (title_id {carrier_tid} / version {carrier_app_version} / {carrier_display_version})\n\n"
            "- Keep the Switch 2 offline\n"
            "- Do not unplug the USB cable during transfer\n"
            "- Approve the update on the Switch 2 itself\n\n"
            "[After starting, on the Switch 2]\n"
            "1. In this app, press \"Start delivery\" and click OK in this confirmation dialog\n"
            "2. On the Switch 2 HOME Menu, select the \"{carrier}\" icon and press the + Button (do not start the game)\n"
            "3. Choose \"Software Update\" -> \"Match Version with Local Users\"\n"
            "4. Select the group \"{nickname}\" and join it\n"
            "5. When the update prompt appears, approve it on the Switch 2\n"
            "6. During transfer, do not unplug USB or power\n\n"
            "Start delivery?\n"
            "(Cancelling sends nothing to the ESP32/Switch 2.)"
        ),
        "confirm_mode_firmware": "Firmware update (full 23.0.1)",
        "eta_range": "{lo:.0f}-{hi:.0f} min",
        "port_detected": "Detected ESP32-S3 (native USB): {device}",
        "port_multiple": "Multiple ESP32-S3 boards found. Select the port to use: {names}",
        "port_not_found": "ESP32-S3 not found. Plug the cable into the native-USB USB-C socket (BOOT/IO0 side), unplug the UART cable, and rescan.",
        "port_uart_only": " (UART CH343 {names} detected, but that side cannot be used.)",
        "deps_missing_frozen": "Missing required libraries: {pkgs}\n\nA library that should be bundled in the exe was not found. Rebuild the exe (app/build_windows.bat).",
        "deps_missing_dev": "Missing required libraries: {pkgs}\n\nInstall them into the Python running this app. Run in PowerShell, then restart:\n\n    \"{exe}\" -m pip install {pkgs_space}\n\nInstalling into a different Python will not help.",
        "pc_server_not_found": "PC_SERVER folder not found: {path}\nSelect the PC_SERVER folder inside the AIO package.",
        "pc_server_incomplete": "The PC_SERVER folder is incomplete.\nSelected folder: {path}\nMissing files: {missing}\n\nSelect the PC_SERVER folder itself, not the AIO folder (e.g. ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "pc_server_nested_hint": "\n\nThis folder looks right: {path}",
        "pc_module_failed": "Could not load PC_SERVER module {name}.py ({e}).\nCheck the PC_SERVER folder selection (the PC_SERVER folder itself, not the AIO folder, e.g. ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "module_not_found": "Module not found: {e}\nInstall dependencies and restart:\n    \"{exe}\" -m pip install pyserial cryptography",
        "file_not_found": "File not found: {path}\nCheck the selected path.",
        "access_denied": "Cannot access: {path}\nCheck the file is not open elsewhere and is readable.",
        "esptool_run": "Running esptool: {args}",
        "exfat_yes": "yes",
        "exfat_no": "no",
    },
}


def tr(lang: str, key: str, **fmt) -> str:
    table = STRINGS.get(lang, STRINGS["en"])
    text = table.get(key) or STRINGS["en"].get(key) or key
    return text.format(**fmt) if fmt else text


def _windows_ui_langid():
    """Windows user UI language LANGID, or None off Windows."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        return ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except Exception:
        return None


def system_language_info(langid=None, locale_name=None):
    """(description, detected) for the OS language, ignoring saved.

    detected is "ja" for a Japanese system, else "en".  The
    description is for the --debug log line (e.g. "ja-JP LANGID
    0x0411"), so a wrong-language start can be diagnosed from the
    log alone.
    """
    if langid is None and locale_name is None:
        # Auto-detect only when nothing was injected: an explicit
        # locale_name (tests, non-Windows fallback) must not be
        # overridden by the host's Windows UI language.
        langid = _windows_ui_langid()
    if langid is not None:
        detected = "ja" if (langid & 0x3FF) == 0x11 else "en"
        return f"Windows LANGID 0x{langid:04x} -> {detected}", detected
    if locale_name is None:
        try:
            locale_name = locale.getlocale()[0] or ""
        except Exception:
            locale_name = ""
    name = (locale_name or "").lower()
    detected = "ja" if name.startswith(("ja", "japanese")) else "en"
    return f"locale {locale_name or '(none)'} -> {detected}", detected


def detect_language(saved=None, langid=None, locale_name=None) -> str:
    """Saved choice wins; else ja for Japanese system, else en.

    langid/locale_name are injectable for tests. Primary language
    id 0x11 is Japanese (e.g. 0x0411 ja-JP).
    """
    if saved in ("ja", "en"):
        return saved
    return system_language_info(langid, locale_name)[1]
