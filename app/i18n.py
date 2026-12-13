"""UI strings (ja/en/es/zh/pt/ko) and system-language detection.

Startup language: saved setting if present, else the Windows UI
language when it is Japanese/Spanish/Chinese/Portuguese/Korean,
English otherwise. The Language
menu can switch at runtime; the choice is persisted in settings.json.
"""

from __future__ import annotations

import locale
import sys

LANGUAGES = ("ja", "en", "es", "zh", "pt", "ko")

STRINGS = {
    "ja": {
        "title": "NX2 Local Updater Windows + ESP32-S3",
        "subtitle": "Windows PC + ESP32-S3 で Switch 2 をローカル更新（23.0.1）",
        "menu_language": "言語",
        "menu_view": "表示",
        "menu_maximize": "最大化",
        "menu_restore": "元のサイズに戻す",
        "menu_zoom": "表示倍率",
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
        "carrier_note_unconfirmed": "title_idは既知（出典: {source}）ですが、\nversion/表示バージョンはNX2で未確認です。サンプル値が入っているので、必要なら手入力で修正してください。",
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
        "guide_status_finalizing": "● 転送完了 — 本体が更新を確定中です。止めずにそのまま待ってください。",
        "guide_status_done": "● 配信完了 — Switch 2側の表示を確認してください。",
        "guide_status_stopped": "● 停止しました。",
        "stats_failed": "統計取得失敗: {e}",
        "delivery_error": "配信エラー:\n{msg}",
        "delivery_done": "配信完了。Switch 2側の表示を確認してください。",
        "delivery_finalizing": "転送100% — 本体の確定待ちです。止めないでください…",
        "delivery_log_file": "配信ログファイル: {path}",
        "delivery_log_saved": "配信ログを保存しました: {path}（困ったときはこのファイルを送ってください）",
        "delivery_log_failed": "配信ログファイルを作成できませんでした（配信は続行します）: {e}",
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
        "port_not_found": "ESP32-S3が見つかりません。ネイティブUSB側のUSB-Cソケット（BOOT/IO0側）にケーブルを挿し、UART側のケーブルは抜いてから再スキャンしてください。それでも認識しない場合は、BOOTボタンを押しながらケーブルを挿してください。",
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
        "menu_view": "View",
        "menu_maximize": "Maximize",
        "menu_restore": "Restore",
        "menu_zoom": "Zoom",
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
        "guide_status_finalizing": "● Transfer complete — the console is finalizing the update. Please wait, do not stop.",
        "guide_status_done": "● Delivery complete — check the Switch 2 screen.",
        "guide_status_stopped": "● Stopped.",
        "stats_failed": "Stats failed: {e}",
        "delivery_error": "Delivery error:\n{msg}",
        "delivery_done": "Delivery complete. Check the Switch 2 screen.",
        "delivery_finalizing": "Transfer 100% — waiting for the console to finalize. Do not stop…",
        "delivery_log_file": "Delivery log file: {path}",
        "delivery_log_saved": "Delivery log saved: {path} (send this file if you need help)",
        "delivery_log_failed": "Could not create the delivery log file (delivery continues): {e}",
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
        "port_not_found": "ESP32-S3 not found. Plug the cable into the native-USB USB-C socket (BOOT/IO0 side), unplug the UART cable, and rescan. If it still does not appear, plug the cable in while holding the BOOT button.",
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
    "es": {
        "title": "NX2 Local Updater Windows + ESP32-S3",
        "subtitle": "Actualiza localmente Switch 2 desde un PC Windows + ESP32-S3 (23.0.1)",
        "menu_language": "Idioma",
        "menu_view": "Ver",
        "menu_maximize": "Maximizar",
        "menu_restore": "Restaurar",
        "menu_zoom": "Zoom",
        "step1": "1. Verificar firmware",
        "step2": "2. Grabar ESP32",
        "step3": "3. Iniciar envío",
        "card_device": "Dispositivo",
        "card_files": "Archivos / carpetas",
        "card_actions": "Acciones",
        "card_log": "Registro",
        "card_guide": "Pasos en la Switch 2",
        "port": "Puerto COM del ESP32",
        "rescan": "Volver a buscar",
        "prod_keys": "prod.keys (Switch 1)",
        "nx1_fw": "Carpeta del volcado FW de Switch 1",
        "nx2_fw_dir": "Carpeta 23.0.1 de Switch 2",
        "pc_server_dir": "Carpeta PC_SERVER",
        "browse": "Examinar…",
        "note_pc_server": "[Importante] PC_SERVER no está incluido en esta aplicación. Consigue AIO NX2 Local Updater v1.0.1 y selecciona la carpeta PC_SERVER que contiene.\nTambién debes aportar tus propios prod.keys, volcado de Switch 1 y firmware de Switch 2 (ninguno está incluido).",
        "nickname": "Apodo",
        "carrier": "Juego portador",
        "carrier_mk8d": "Mario Kart 8 Deluxe",
        "carrier_odyssey": "Super Mario Odyssey",
        "carrier_botw": "The Legend of Zelda: Breath of the Wild",
        "carrier_minecraft": "Minecraft",
        "carrier_civ7": "Civilization VII",
        "carrier_custom": "Personalizado (manual)",
        "carrier_tid": "title_id",
        "carrier_app_version": "versión",
        "carrier_display_version": "Versión visible",
        "carrier_note_confirmed": "Preajuste conocido (valores config.ini de informes de éxito de NX2). MK8D usa la versión 0 / 3.0.4 probada en la ruta PC.",
        "carrier_note_unconfirmed": "El title_id es conocido (fuente: {source}), pero la versión/versión visible no están confirmadas para NX2. Hay valores de ejemplo; edítalos manualmente si hace falta.",
        "carrier_note_custom": "Introduce title_id / versión / versión visible manualmente (p. ej. 0x0100152000022000 / 0x40000 / 4.0.1).",
        "carrier_invalid_title": "Configuración del portador no válida",
        "carrier_invalid": "Comprueba la configuración del portador:\n{msg}",
        "channel": "Canal",
        "validate": "Verificar firmware",
        "flash": "Grabar ESP32",
        "start": "Iniciar envío",
        "stop": "Detener",
        "status_fw_ng": "● Sin verificar: verifica primero el firmware",
        "status_fw_ok": "● Verificado: puedes grabar el ESP32",
        "status_flash_ng": "● Sin grabar: graba el ESP32 antes del envío.\n(una vez por sesión, aunque ya esté grabado)",
        "status_flash_ok": "● Grabación completa: listo para iniciar el envío",
        "pick_prod_keys": "Seleccionar prod.keys",
        "pick_folder": "Seleccionar carpeta",
        "all_files": "Todos los archivos",
        "delivering": "Enviando… {pct}%",
        "delivering_rate": "Enviando… {pct}% ({mib} MiB, {rate} MiB/s, quedan ~{eta} min)",
        "verifying_pct": "Verificando firmware… {pct}% ({done}/{total} archivos)",
        "verifying_done": "Verificación completa 100%",
        "verify_failed_label": "Verificación fallida",
        "flashing": "Grabando ESP32…",
        "flashing_pct": "Grabando ESP32… {pct}%",
        "flash_done_label": "Grabación completa 100%",
        "flash_failed_label": "Grabación fallida",
        "deps_missing_title": "Faltan dependencias",
        "deps_missing_log": "Faltan dependencias: {pkgs}",
        "port_scan_failed": "Error al buscar puertos: {e} (comprueba pyserial)",
        "uart_excluded": "(UART CH343 {names} excluido. Desconecta el cable UART durante los experimentos.)",
        "preflight_failed_title": "Comprobación previa fallida",
        "preflight_ng": "Comprobación previa fallida:\n{msg}",
        "missing_input_title": "Falta información",
        "validate_missing": "Selecciona la carpeta PC_SERVER y la carpeta 23.0.1.",
        "validate_ok": "Verificación correcta: la carpeta de firmware es válida.",
        "validate_ng": "Verificación fallida:\n{msg}",
        "validate_failed_title": "Verificación del firmware fallida",
        "validate_failed_body": "La verificación falló.\n\n{msg}",
        "port_not_selected_title": "Sin puerto seleccionado",
        "port_not_selected": "No hay ningún puerto COM del ESP32-S3 seleccionado.",
        "flash_bins_missing_title": "Faltan binarios de firmware",
        "flash_bins_missing": "Faltan estos archivos en app/firmware_bins/:\n{missing}\n\nCopia las salidas de firmware/build/ (bootloader/bootloader.bin, partition_table/partition-table.bin, nx2_esp32_radio.bin). Consulta firmware_bins/README.md.",
        "flash_confirm_title": "Confirmar grabación",
        "flash_confirm": "Grabar firmware en el ESP32-S3 en {port}.\n¿Está desconectado el cable UART?",
        "flash_done": "Grabación completa. Pulsa RST para arranque normal.",
        "flash_done_title": "Grabación completa",
        "flash_done_dialog": "La grabación del ESP32 terminó.\n\nSe intentó un reinicio automático, pero para estar seguro pulsa el botón RST (EN) de la placa para arranque normal y espera unos segundos antes de iniciar el envío.\n(Justo después de grabar, la placa puede seguir en modo descarga y HELLO puede agotar el tiempo.)",
        "flash_auto_reset": "Intento de reinicio automático: {result}",
        "hello_failed_title": "El ESP32 no responde",
        "hello_failed_rst": "El ESP32 no respondió a HELLO (reintentos agotados).\n\nPulsa el botón RST (EN) de la placa para arranque normal, espera unos segundos e inicia el envío de nuevo. Mantén desconectado el cable del lado UART.",
        "flash_failed": "Grabación fallida (código de salida {rc}). Mantén BOOT, pulsa RST para entrar en modo descarga y reintenta.",
        "esptool_start_failed": "No se pudo iniciar esptool: {e} (comprueba pip install esptool)",
        "esptool_not_bundled": "esptool no está incluido: {e}. Se requiere recompilar (app/build_windows.bat).",
        "esptool_error": "Error de esptool: {e}",
        "start_missing": "Selecciona el puerto, prod.keys, volcado de Switch 1, carpeta 23.0.1 y carpeta PC_SERVER.",
        "checking": "Comprobando firmware…",
        "precheck_log": "Comprobación previa al envío (solo validación de carpeta; no se envió nada al ESP32/Switch 2)…",
        "precheck_ng": "Comprobación previa fallida:\n{msg}",
        "precheck_failed_label": "Comprobación fallida (envío no iniciado)",
        "precheck_failed_title": "Comprobación de firmware fallida",
        "precheck_failed_body": "El envío no puede empezar porque la comprobación falló.\n\nMotivo: {reason}\n\nNo se envió nada al ESP32/Switch 2.",
        "start_confirm_title": "Confirmar inicio del envío",
        "cancelled_log": "Envío cancelado. No se envió nada al ESP32/Switch 2.",
        "cancelled_label": "Cancelado.",
        "preparing": "Preparando envío…",
        "waiting_join": "Esperando: selecciona \"{nickname}\" en la Switch 2 y únete.",
        "guide_steps": (
            "1. En esta aplicación, pulsa \"Iniciar envío\" y haz clic en Aceptar en el diálogo de confirmación\n"
            "2. En el menú HOME de Switch 2, selecciona el icono de \"{carrier}\" y pulsa el botón + (no inicies el juego)\n"
            "3. Elige \"Actualización de software\" -> \"Igualar versión con usuarios cercanos\"\n"
            "4. Selecciona el grupo \"{nickname}\" y únete\n"
            "5. Cuando aparezca el aviso de actualización, apruébalo en la Switch 2\n"
            "6. Durante la transferencia, no desconectes USB ni la alimentación (mantén la Switch 2 sin conexión)"
        ),
        "guide_status_idle": "Pulsa Iniciar envío y aquí se mostrarán los pasos de la Switch 2.",
        "guide_status_waiting": "● Esperando — únete al grupo desde la Switch 2 con los pasos siguientes.",
        "guide_status_joined": "● La Switch 2 se unió al grupo — aprueba el aviso de actualización en la consola.",
        "guide_status_transferring": "● Transfiriendo — no desconectes USB ni la alimentación.",
        "guide_status_finalizing": "● Transferencia completa — la consola está finalizando la actualización. Espera, no detengas.",
        "guide_status_done": "● Envío completo — comprueba la pantalla de la Switch 2.",
        "guide_status_stopped": "● Detenido.",
        "stats_failed": "Error de estadísticas: {e}",
        "delivery_error": "Error de envío:\n{msg}",
        "delivery_done": "Envío completo. Comprueba la pantalla de la Switch 2.",
        "delivery_finalizing": "Transferencia 100% — esperando a que la consola finalice. No detengas…",
        "delivery_log_file": "Archivo de registro del envío: {path}",
        "delivery_log_saved": "Registro del envío guardado: {path} (envía este archivo si necesitas ayuda)",
        "delivery_log_failed": "No se pudo crear el archivo de registro (el envío continúa): {e}",
        "stopped": "Detenido.",
        "stop_requested": "Detención solicitada…",
        "confirm_body": (
            "Resultados de la comprobación del firmware de Switch 2\n"
            "- Carpeta: {fw_dir}\n"
            "- Archivos: {file_count} (metas {meta_count})\n"
            "- Tamaño total: {total_mib:.1f} MiB\n"
            "- Versión SystemUpdate: 0x{ver:08x}\n"
            "- Modo de envío: {mode_line}\n"
            "- exFAT: {exfat}\n"
            "- Verificación SHA-256: correcta (archivos coinciden)\n"
            "- Tiempo estimado de transferencia: {eta}\n"
            "- Puerto COM: {port}\n"
            "- Apodo: {nickname}\n"
            "- Canal: {channel}\n"
            "- Portador: {carrier} (title_id {carrier_tid} / versión {carrier_app_version} / {carrier_display_version})\n\n"
            "- Mantén la Switch 2 sin conexión\n"
            "- No desconectes el cable USB durante la transferencia\n"
            "- Aprueba la actualización en la propia Switch 2\n\n"
            "[Después de empezar, en la Switch 2]\n"
            "1. En esta aplicación, pulsa \"Iniciar envío\" y haz clic en Aceptar en este diálogo\n"
            "2. En el menú HOME de Switch 2, selecciona el icono de \"{carrier}\" y pulsa el botón + (no inicies el juego)\n"
            "3. Elige \"Actualización de software\" -> \"Igualar versión con usuarios cercanos\"\n"
            "4. Selecciona el grupo \"{nickname}\" y únete\n"
            "5. Cuando aparezca el aviso de actualización, apruébalo en la Switch 2\n"
            "6. Durante la transferencia, no desconectes USB ni la alimentación\n\n"
            "¿Iniciar el envío?\n"
            "(Cancelar no envía nada al ESP32/Switch 2.)"
        ),
        "confirm_mode_firmware": "Actualización de firmware (23.0.1 completo)",
        "eta_range": "{lo:.0f}-{hi:.0f} min",
        "port_detected": "ESP32-S3 detectado (USB nativo): {device}",
        "port_multiple": "Se encontraron varios ESP32-S3. Selecciona el puerto: {names}",
        "port_not_found": "ESP32-S3 no encontrado. Conecta el cable al conector USB-C de USB nativo (lado BOOT/IO0), desconecta el cable UART y vuelve a buscar. Si aún no aparece, conecta el cable manteniendo pulsado el botón BOOT.",
        "port_uart_only": " (UART CH343 {names} detectado, pero ese lado no se puede usar.)",
        "deps_missing_frozen": "Faltan bibliotecas necesarias: {pkgs}\n\nNo se encontró una biblioteca que debería estar incluida en el exe. Recompila el exe (app/build_windows.bat).",
        "deps_missing_dev": "Faltan bibliotecas necesarias: {pkgs}\n\nInstálalas en el Python que ejecuta esta aplicación. Ejecuta en PowerShell y reinicia:\n\n    \"{exe}\" -m pip install {pkgs_space}\n\nInstalarlas en otro Python no ayudará.",
        "pc_server_not_found": "Carpeta PC_SERVER no encontrada: {path}\nSelecciona la carpeta PC_SERVER dentro del paquete AIO.",
        "pc_server_incomplete": "La carpeta PC_SERVER está incompleta.\nCarpeta seleccionada: {path}\nArchivos que faltan: {missing}\n\nSelecciona la propia carpeta PC_SERVER, no la carpeta AIO (p. ej. ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "pc_server_nested_hint": "\n\nEsta carpeta parece correcta: {path}",
        "pc_module_failed": "No se pudo cargar el módulo PC_SERVER {name}.py ({e}).\nComprueba la selección de la carpeta PC_SERVER (la propia carpeta PC_SERVER, no la carpeta AIO, p. ej. ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "module_not_found": "Módulo no encontrado: {e}\nInstala las dependencias y reinicia:\n    \"{exe}\" -m pip install pyserial cryptography",
        "file_not_found": "Archivo no encontrado: {path}\nComprueba la ruta seleccionada.",
        "access_denied": "No se puede acceder: {path}\nComprueba que el archivo no esté abierto en otro sitio y se pueda leer.",
        "esptool_run": "Ejecutando esptool: {args}",
        "exfat_yes": "sí",
        "exfat_no": "no",
    },
    "zh": {
        "title": "NX2 Local Updater Windows + ESP32-S3",
        "subtitle": "通过 Windows 电脑 + ESP32-S3 本地更新 Switch 2（23.0.1）",
        "menu_language": "语言",
        "menu_view": "查看",
        "menu_maximize": "最大化",
        "menu_restore": "还原",
        "menu_zoom": "缩放",
        "step1": "1. 验证固件",
        "step2": "2. 写入 ESP32",
        "step3": "3. 开始发送",
        "card_device": "设备",
        "card_files": "文件 / 文件夹",
        "card_actions": "执行",
        "card_log": "日志",
        "card_guide": "Switch 2 上的操作步骤",
        "port": "ESP32 COM 端口",
        "rescan": "重新扫描",
        "prod_keys": "prod.keys（Switch 1）",
        "nx1_fw": "Switch 1 FW 转储文件夹",
        "nx2_fw_dir": "Switch 2 23.0.1 文件夹",
        "pc_server_dir": "PC_SERVER 文件夹",
        "browse": "浏览…",
        "note_pc_server": "【重要】本应用不包含 PC_SERVER。请获取 AIO NX2 Local Updater v1.0.1，并选择其中的 PC_SERVER 文件夹。\nprod.keys、Switch 1 转储和 Switch 2 固件也需要自行准备（均未捆绑）。",
        "nickname": "昵称",
        "carrier": "载体游戏",
        "carrier_mk8d": "马力欧卡丁车8 豪华版",
        "carrier_odyssey": "超级马力欧 奥德赛",
        "carrier_botw": "塞尔达传说 旷野之息",
        "carrier_minecraft": "Minecraft",
        "carrier_civ7": "Civilization VII",
        "carrier_custom": "自定义（手动输入）",
        "carrier_tid": "title_id",
        "carrier_app_version": "version",
        "carrier_display_version": "显示版本",
        "carrier_note_confirmed": "已知预设（NX2 成功报告中的 config.ini 值）。马车8使用 PC 路线已验证的 version 0 / 3.0.4。",
        "carrier_note_unconfirmed": "title_id 已知（来源：{source}），但 version/显示版本在 NX2 中未确认。已填入示例值，如有需要请手动修改。",
        "carrier_note_custom": "请手动输入 title_id / version / 显示版本（例如 0x0100152000022000 / 0x40000 / 4.0.1）。",
        "carrier_invalid_title": "载体设置无效",
        "carrier_invalid": "请检查载体设置：\n{msg}",
        "channel": "频道",
        "validate": "验证固件",
        "flash": "写入 ESP32",
        "start": "开始发送",
        "stop": "停止",
        "status_fw_ng": "● 未验证：请先验证固件",
        "status_fw_ok": "● 验证通过：可以写入 ESP32",
        "status_flash_ng": "● 未写入：发送前请写入 ESP32。\n（每个会话需要一次，即使已写入）",
        "status_flash_ok": "● 写入完成：可以开始发送",
        "pick_prod_keys": "选择 prod.keys",
        "pick_folder": "选择文件夹",
        "all_files": "所有文件",
        "delivering": "发送中… {pct}%",
        "delivering_rate": "发送中… {pct}%（{mib} MiB，{rate} MiB/s，剩余约 {eta} 分钟）",
        "verifying_pct": "验证固件中… {pct}%（{done}/{total} 个文件）",
        "verifying_done": "验证完成 100%",
        "verify_failed_label": "验证失败",
        "flashing": "写入 ESP32 中…",
        "flashing_pct": "写入 ESP32 中… {pct}%",
        "flash_done_label": "写入完成 100%",
        "flash_failed_label": "写入失败",
        "deps_missing_title": "缺少依赖库",
        "deps_missing_log": "缺少依赖库：{pkgs}",
        "port_scan_failed": "端口扫描失败：{e}（请检查 pyserial）",
        "uart_excluded": "（已排除 UART 侧 CH343 {names}。实验期间请拔下 UART 线缆。）",
        "preflight_failed_title": "预检查失败",
        "preflight_ng": "预检查失败：\n{msg}",
        "missing_input_title": "未输入",
        "validate_missing": "请选择 PC_SERVER 文件夹和 23.0.1 文件夹。",
        "validate_ok": "验证通过：固件文件夹有效。",
        "validate_ng": "验证失败：\n{msg}",
        "validate_failed_title": "固件验证失败",
        "validate_failed_body": "验证失败。\n\n{msg}",
        "port_not_selected_title": "未选择端口",
        "port_not_selected": "未选择 ESP32-S3 的 COM 端口。",
        "flash_bins_missing_title": "缺少固件文件",
        "flash_bins_missing": "app/firmware_bins/ 中缺少以下文件：\n{missing}\n\n请复制 firmware/build/ 的输出（bootloader/bootloader.bin、partition_table/partition-table.bin、nx2_esp32_radio.bin）。详见 firmware_bins/README.md。",
        "flash_confirm_title": "写入确认",
        "flash_confirm": "将固件写入 {port} 上的 ESP32-S3。\nUART 线缆已拔下吗？",
        "flash_done": "写入完成。请按 RST 正常启动。",
        "flash_done_title": "写入完成",
        "flash_done_dialog": "ESP32 写入已完成。\n\n已尝试自动复位，但为确保正常，请按开发板上的 RST（EN）按钮正常启动，等待几秒后再开始发送。\n（刚写入后可能仍处于下载模式，HELLO 可能超时。）",
        "flash_auto_reset": "自动复位尝试：{result}",
        "hello_failed_title": "ESP32 无响应",
        "hello_failed_rst": "ESP32 未响应 HELLO（已重试）。\n\n请按开发板上的 RST（EN）按钮正常启动，等待几秒后再次开始发送。UART 侧线缆保持拔下。",
        "flash_failed": "写入失败（退出代码 {rc}）。请按住 BOOT 并按 RST 进入下载模式后重试。",
        "esptool_start_failed": "无法启动 esptool：{e}（请检查 pip install esptool）",
        "esptool_not_bundled": "esptool 未捆绑：{e}。需要重新构建（app/build_windows.bat）。",
        "esptool_error": "esptool 错误：{e}",
        "start_missing": "请选择端口、prod.keys、Switch 1 转储、23.0.1 文件夹和 PC_SERVER 文件夹。",
        "checking": "检查固件中…",
        "precheck_log": "发送前检查中（仅验证文件夹，未向 ESP32/Switch 2 发送任何内容）…",
        "precheck_ng": "发送前检查失败：\n{msg}",
        "precheck_failed_label": "检查失败（未开始发送）",
        "precheck_failed_title": "固件检查失败",
        "precheck_failed_body": "检查失败，无法开始发送。\n\n原因：{reason}\n\n未向 ESP32/Switch 2 发送任何内容。",
        "start_confirm_title": "确认开始发送",
        "cancelled_log": "已取消发送。未向 ESP32/Switch 2 发送任何内容。",
        "cancelled_label": "已取消。",
        "preparing": "准备发送中…",
        "waiting_join": "等待中：请在 Switch 2 上选择“{nickname}”并加入。",
        "guide_steps": (
            "1. 在本应用中点击“开始发送”，并在确认对话框中点击确定\n"
            "2. 在 Switch 2 的 HOME 菜单中选择“{carrier}”图标并按 + 按钮（不要启动游戏）\n"
            "3. 选择“软件更新”→“与附近的人统一版本”\n"
            "4. 选择群组“{nickname}”并加入\n"
            "5. 出现更新确认后，在 Switch 2 本机上批准\n"
            "6. 传输期间不要断开 USB 线缆和电源（Switch 2 不要联网）"
        ),
        "guide_status_idle": "点击开始发送后，这里会显示 Switch 2 上的操作步骤。",
        "guide_status_waiting": "● 等待发送 — 请按下方步骤从 Switch 2 加入群组。",
        "guide_status_joined": "● Switch 2 已加入群组 — 出现更新确认后请在本机批准。",
        "guide_status_transferring": "● 传输中 — 请勿断开 USB 线缆和电源。",
        "guide_status_finalizing": "● 传输完成 — 主机正在确认更新。请等待，不要停止。",
        "guide_status_done": "● 发送完成 — 请确认 Switch 2 屏幕。",
        "guide_status_stopped": "● 已停止。",
        "stats_failed": "获取统计失败：{e}",
        "delivery_error": "发送错误：\n{msg}",
        "delivery_done": "发送完成。请确认 Switch 2 屏幕。",
        "delivery_finalizing": "传输100% — 等待主机确认更新。请勿停止…",
        "delivery_log_file": "发送日志文件：{path}",
        "delivery_log_saved": "发送日志已保存：{path}（需要帮助时请发送此文件）",
        "delivery_log_failed": "无法创建发送日志文件（发送继续）：{e}",
        "stopped": "已停止。",
        "stop_requested": "已接受停止请求…",
        "confirm_body": (
            "Switch 2 固件检查结果\n"
            "・文件夹：{fw_dir}\n"
            "・文件数：{file_count}（meta {meta_count}）\n"
            "・总大小：{total_mib:.1f} MiB\n"
            "・SystemUpdate 版本：0x{ver:08x}\n"
            "・发送模式：{mode_line}\n"
            "・exFAT：{exfat}\n"
            "・SHA-256 验证：通过（发送文件一致）\n"
            "・预计传输时间：{eta}\n"
            "・COM 端口：{port}\n"
            "・昵称：{nickname}\n"
            "・频道：{channel}\n"
            "・载体：{carrier}（title_id {carrier_tid} / version {carrier_app_version} / {carrier_display_version}）\n\n"
            "・Switch 2 不要联网\n"
            "・传输期间不要拔下 USB 线缆\n"
            "・更新批准在 Switch 2 本机上进行\n\n"
            "【开始后 Switch 2 上的操作】\n"
            "1. 在本应用中点击“开始发送”，并在本确认对话框中点击确定\n"
            "2. 在 Switch 2 的 HOME 菜单中选择“{carrier}”图标并按 + 按钮（不要启动游戏）\n"
            "3. 选择“软件更新”→“与附近的人统一版本”\n"
            "4. 选择群组“{nickname}”并加入\n"
            "5. 出现更新确认后，在 Switch 2 本机上批准\n"
            "6. 传输期间不要断开 USB 线缆和电源\n\n"
            "开始发送吗？\n"
            "（取消时不会向 ESP32/Switch 2 发送任何内容）"
        ),
        "confirm_mode_firmware": "固件更新（23.0.1 全部）",
        "eta_range": "{lo:.0f}～{hi:.0f} 分钟",
        "port_detected": "已检测到 ESP32-S3（原生 USB）：{device}",
        "port_multiple": "找到多个 ESP32-S3。请选择要使用的端口：{names}",
        "port_not_found": "未找到 ESP32-S3。请将线缆插入原生 USB 侧的 USB-C 接口（BOOT/IO0 侧），拔下 UART 线缆后重新扫描。如果仍未出现，请按住 BOOT 按钮插入线缆。",
        "port_uart_only": "（已检测到 UART 侧 CH343 {names}，但该侧无法使用）",
        "deps_missing_frozen": "缺少所需库：{pkgs}\n\n未找到本应捆绑在 exe 中的库。请重新构建 exe（app/build_windows.bat）。",
        "deps_missing_dev": "缺少所需库：{pkgs}\n\n请安装到运行本应用的 Python 中。在 PowerShell 中执行后重启：\n\n    \"{exe}\" -m pip install {pkgs_space}\n\n安装到其他 Python 不会生效。",
        "pc_server_not_found": "未找到 PC_SERVER 文件夹：{path}\n请选择 AIO 包内的 PC_SERVER 文件夹。",
        "pc_server_incomplete": "PC_SERVER 文件夹内容不完整。\n所选文件夹：{path}\n缺少文件：{missing}\n\n请选择 PC_SERVER 文件夹本身，而不是 AIO 文件夹（例如 ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER）。",
        "pc_server_nested_hint": "\n\n这个文件夹看起来是对的：{path}",
        "pc_module_failed": "无法加载 PC_SERVER 模块 {name}.py（{e}）。\n请确认 PC_SERVER 文件夹选择正确（PC_SERVER 文件夹本身，而不是 AIO 文件夹，例如 ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER）。",
        "module_not_found": "未找到模块：{e}\n请安装依赖后重启：\n    \"{exe}\" -m pip install pyserial cryptography",
        "file_not_found": "未找到文件：{path}\n请确认所选路径正确。",
        "access_denied": "无法访问：{path}\n请确认文件未被其他应用打开且可读取。",
        "esptool_run": "运行 esptool：{args}",
        "exfat_yes": "有",
        "exfat_no": "无",
    },
    "pt": {
        "title": "NX2 Local Updater Windows + ESP32-S3",
        "subtitle": "Atualize o Switch 2 localmente a partir de um PC Windows + ESP32-S3 (23.0.1)",
        "menu_language": "Idioma",
        "menu_view": "Exibir",
        "menu_maximize": "Maximizar",
        "menu_restore": "Restaurar",
        "menu_zoom": "Zoom",
        "step1": "1. Verificar firmware",
        "step2": "2. Gravar no ESP32",
        "step3": "3. Iniciar envio",
        "card_device": "Dispositivo",
        "card_files": "Arquivos / pastas",
        "card_actions": "Ações",
        "card_log": "Registro",
        "card_guide": "Passos no Switch 2",
        "port": "Porta COM do ESP32",
        "rescan": "Procurar novamente",
        "prod_keys": "prod.keys (Switch 1)",
        "nx1_fw": "Pasta do dump de FW do Switch 1",
        "nx2_fw_dir": "Pasta 23.0.1 do Switch 2",
        "pc_server_dir": "Pasta PC_SERVER",
        "browse": "Procurar…",
        "note_pc_server": "[Importante] O PC_SERVER não está incluído neste aplicativo. Obtenha o AIO NX2 Local Updater v1.0.1 e selecione a pasta PC_SERVER dentro dele.\nVocê também precisa fornecer seu próprio prod.keys, dump do Switch 1 e firmware do Switch 2 (nenhum deles está incluído).",
        "nickname": "Apelido",
        "carrier": "Jogo transportador",
        "carrier_mk8d": "Mario Kart 8 Deluxe",
        "carrier_odyssey": "Super Mario Odyssey",
        "carrier_botw": "The Legend of Zelda: Breath of the Wild",
        "carrier_minecraft": "Minecraft",
        "carrier_civ7": "Civilization VII",
        "carrier_custom": "Personalizado (manual)",
        "carrier_tid": "title_id",
        "carrier_app_version": "versão",
        "carrier_display_version": "Versão exibida",
        "carrier_note_confirmed": "Predefinição conhecida (valores do config.ini de relatos de sucesso do NX2). O MK8D usa a versão 0 / 3.0.4 comprovada na rota pelo PC.",
        "carrier_note_unconfirmed": "O ID do Título é conhecido (fonte: {source}), mas a versão/versão de exibição não foram confirmadas para o NX2. Valores de exemplo são preenchidos previamente; edite manualmente, se necessário.",
        "carrier_note_custom": "Digite title_id / versão / versão exibida manualmente (ex.: 0x0100152000022000 / 0x40000 / 4.0.1).",
        "carrier_invalid_title": "Configurações do transportador inválidas",
        "carrier_invalid": "Verifique as configurações do transportador:\n{msg}",
        "channel": "Canal",
        "validate": "Verificar firmware",
        "flash": "Gravar no ESP32",
        "start": "Iniciar envio",
        "stop": "Parar",
        "status_fw_ng": "● Não verificado: verifique o firmware primeiro",
        "status_fw_ok": "● Verificado: você pode gravar no ESP32",
        "status_flash_ng": "● Não gravado: grave no ESP32 antes do envio.\n(uma vez por sessão, mesmo que já tenha sido gravado)",
        "status_flash_ok": "● Gravação concluída: pronto para iniciar o envio",
        "pick_prod_keys": "Selecionar prod.keys",
        "pick_folder": "Selecionar pasta",
        "all_files": "Todos os arquivos",
        "delivering": "Enviando… {pct}%",
        "delivering_rate": "Enviando… {pct}% ({mib} MiB, {rate} MiB/s, faltam ~{eta} min)",
        "verifying_pct": "Verificando firmware… {pct}% ({done}/{total} arquivos)",
        "verifying_done": "Verificação concluída 100%",
        "verify_failed_label": "Falha na verificação",
        "flashing": "Gravando no ESP32…",
        "flashing_pct": "Gravando no ESP32… {pct}%",
        "flash_done_label": "Gravação concluída 100%",
        "flash_failed_label": "Falha na gravação",
        "deps_missing_title": "Dependências ausentes",
        "deps_missing_log": "Dependências ausentes: {pkgs}",
        "port_scan_failed": "Falha ao procurar portas: {e} (verifique o pyserial)",
        "uart_excluded": "(UART CH343 {names} excluído. Desconecte o cabo UART durante os experimentos.)",
        "preflight_failed_title": "Falha na verificação prévia",
        "preflight_ng": "Falha na verificação prévia:\n{msg}",
        "missing_input_title": "Informação ausente",
        "validate_missing": "Selecione a pasta PC_SERVER e a pasta 23.0.1.",
        "validate_ok": "Verificação OK: a pasta de firmware é válida.",
        "validate_ng": "Falha na verificação:\n{msg}",
        "validate_failed_title": "Falha na verificação do firmware",
        "validate_failed_body": "A verificação falhou.\n\n{msg}",
        "port_not_selected_title": "Nenhuma porta selecionada",
        "port_not_selected": "Nenhuma porta COM do ESP32-S3 está selecionada.",
        "flash_bins_missing_title": "Binários de firmware ausentes",
        "flash_bins_missing": "Estes arquivos estão ausentes em app/firmware_bins/:\n{missing}\n\nCopie as saídas de firmware/build/ (bootloader/bootloader.bin, partition_table/partition-table.bin, nx2_esp32_radio.bin). Consulte firmware_bins/README.md.",
        "flash_confirm_title": "Confirmar gravação",
        "flash_confirm": "Gravar o firmware no ESP32-S3 em {port}.\nO cabo UART está desconectado?",
        "flash_done": "Gravação concluída. Pressione RST para inicialização normal.",
        "flash_done_title": "Gravação concluída",
        "flash_done_dialog": "A gravação do ESP32 foi concluída.\n\nUma reinicialização automática foi tentada, mas, para garantir, pressione o botão RST (EN) da placa para inicialização normal e aguarde alguns segundos antes de iniciar o envio.\n(Logo após a gravação, a placa pode ainda estar em modo de download e o HELLO pode expirar.)",
        "flash_auto_reset": "Tentativa de reinicialização automática: {result}",
        "hello_failed_title": "ESP32 não responde",
        "hello_failed_rst": "O ESP32 não respondeu ao HELLO (tentativas esgotadas).\n\nPressione o botão RST (EN) da placa para inicialização normal, aguarde alguns segundos e inicie o envio novamente. Mantenha o cabo do lado UART desconectado.",
        "flash_failed": "Falha na gravação (código de saída {rc}). Segure BOOT, pressione RST para entrar no modo de download e tente novamente.",
        "esptool_start_failed": "Não foi possível iniciar o esptool: {e} (verifique pip install esptool)",
        "esptool_not_bundled": "O esptool não está incluído: {e}. É necessário recompilar (app/build_windows.bat).",
        "esptool_error": "Erro do esptool: {e}",
        "start_missing": "Selecione a porta, prod.keys, dump do Switch 1, pasta 23.0.1 e pasta PC_SERVER.",
        "checking": "Verificando firmware…",
        "precheck_log": "Verificação prévia ao envio (apenas validação da pasta; nada foi enviado ao ESP32/Switch 2)…",
        "precheck_ng": "Falha na verificação prévia ao envio:\n{msg}",
        "precheck_failed_label": "Falha na verificação (envio não iniciado)",
        "precheck_failed_title": "Falha na verificação do firmware",
        "precheck_failed_body": "O envio não pode começar porque a verificação falhou.\n\nMotivo: {reason}\n\nNada foi enviado ao ESP32/Switch 2.",
        "start_confirm_title": "Confirmar início do envio",
        "cancelled_log": "Envio cancelado. Nada foi enviado ao ESP32/Switch 2.",
        "cancelled_label": "Cancelado.",
        "preparing": "Preparando envio…",
        "waiting_join": "Aguardando: selecione \"{nickname}\" no Switch 2 e entre.",
        "guide_steps": (
            "1. Neste aplicativo, pressione \"Iniciar envio\" e clique em OK na caixa de diálogo de confirmação\n"
            "2. No menu HOME do Switch 2, selecione o ícone de \"{carrier}\" e pressione o botão + (não inicie o jogo)\n"
            "3. Escolha \"Atualização do programa\" -> \"Igualar a versão com usuários locais\"\n"
            "4. Selecione o grupo \"{nickname}\" e entre nele\n"
            "5. Quando o aviso de atualização aparecer, aprove-o no Switch 2\n"
            "6. Durante a transferência, não desconecte o USB nem a energia (mantenha o Switch 2 offline)"
        ),
        "guide_status_idle": "Pressione Iniciar envio e os passos no Switch 2 serão exibidos aqui.",
        "guide_status_waiting": "● Aguardando — entre no grupo pelo Switch 2 seguindo os passos abaixo.",
        "guide_status_joined": "● O Switch 2 entrou no grupo — aprove o aviso de atualização no console.",
        "guide_status_transferring": "● Transferindo — não desconecte o USB nem a energia.",
        "guide_status_finalizing": "● Transferência concluída — o console está finalizando a atualização. Aguarde, não pare.",
        "guide_status_done": "● Envio concluído — verifique a tela do Switch 2.",
        "guide_status_stopped": "● Parado.",
        "stats_failed": "Falha nas estatísticas: {e}",
        "delivery_error": "Erro no envio:\n{msg}",
        "delivery_done": "Envio concluído. Verifique a tela do Switch 2.",
        "delivery_finalizing": "Transferência 100% — aguardando o console finalizar. Não pare…",
        "delivery_log_file": "Arquivo de registro do envio: {path}",
        "delivery_log_saved": "Registro do envio salvo: {path} (envie este arquivo se precisar de ajuda)",
        "delivery_log_failed": "Não foi possível criar o arquivo de registro do envio (o envio continua): {e}",
        "stopped": "Parado.",
        "stop_requested": "Parada solicitada…",
        "confirm_body": (
            "Resultados da verificação do firmware do Switch 2\n"
            "- Pasta: {fw_dir}\n"
            "- Arquivos: {file_count} (metas {meta_count})\n"
            "- Tamanho total: {total_mib:.1f} MiB\n"
            "- Versão do SystemUpdate: 0x{ver:08x}\n"
            "- Modo de envio: {mode_line}\n"
            "- exFAT: {exfat}\n"
            "- Verificação SHA-256: OK (arquivos correspondem)\n"
            "- Tempo estimado de transferência: {eta}\n"
            "- Porta COM: {port}\n"
            "- Apelido: {nickname}\n"
            "- Canal: {channel}\n"
            "- Transportador: {carrier} (title_id {carrier_tid} / versão {carrier_app_version} / {carrier_display_version})\n\n"
            "- Mantenha o Switch 2 offline\n"
            "- Não desconecte o cabo USB durante a transferência\n"
            "- Aprove a atualização no próprio Switch 2\n\n"
            "[Depois de iniciar, no Switch 2]\n"
            "1. Neste aplicativo, pressione \"Iniciar envio\" e clique em OK nesta caixa de diálogo de confirmação\n"
            "2. No menu HOME do Switch 2, selecione o ícone de \"{carrier}\" e pressione o botão + (não inicie o jogo)\n"
            "3. Escolha \"Atualização do programa\" -> \"Igualar a versão com usuários locais\"\n"
            "4. Selecione o grupo \"{nickname}\" e entre nele\n"
            "5. Quando o aviso de atualização aparecer, aprove-o no Switch 2\n"
            "6. Durante a transferência, não desconecte o USB nem a energia\n\n"
            "Iniciar o envio?\n"
            "(Cancelar não envia nada ao ESP32/Switch 2.)"
        ),
        "confirm_mode_firmware": "Atualização de firmware (23.0.1 completo)",
        "eta_range": "{lo:.0f}-{hi:.0f} min",
        "port_detected": "ESP32-S3 detectado (USB nativo): {device}",
        "port_multiple": "Várias placas ESP32-S3 encontradas. Selecione a porta a usar: {names}",
        "port_not_found": "ESP32-S3 não encontrado. Conecte o cabo ao conector USB-C de USB nativo (lado BOOT/IO0), desconecte o cabo UART e procure novamente. Se ainda não aparecer, conecte o cabo segurando o botão BOOT.",
        "port_uart_only": " (UART CH343 {names} detectado, mas esse lado não pode ser usado.)",
        "deps_missing_frozen": "Bibliotecas necessárias ausentes: {pkgs}\n\nUma biblioteca que deveria estar incluída no exe não foi encontrada. Recompile o exe (app/build_windows.bat).",
        "deps_missing_dev": "Bibliotecas necessárias ausentes: {pkgs}\n\nInstale-as no Python que executa este aplicativo. Execute no PowerShell e reinicie:\n\n    \"{exe}\" -m pip install {pkgs_space}\n\nInstalar em outro Python não ajudará.",
        "pc_server_not_found": "Pasta PC_SERVER não encontrada: {path}\nSelecione a pasta PC_SERVER dentro do pacote AIO.",
        "pc_server_incomplete": "A pasta PC_SERVER está incompleta.\nPasta selecionada: {path}\nArquivos ausentes: {missing}\n\nSelecione a própria pasta PC_SERVER, não a pasta AIO (ex.: ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "pc_server_nested_hint": "\n\nEsta pasta parece correta: {path}",
        "pc_module_failed": "Não foi possível carregar o módulo PC_SERVER {name}.py ({e}).\nVerifique a seleção da pasta PC_SERVER (a própria pasta PC_SERVER, não a pasta AIO, ex.: ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "module_not_found": "Módulo não encontrado: {e}\nInstale as dependências e reinicie:\n    \"{exe}\" -m pip install pyserial cryptography",
        "file_not_found": "Arquivo não encontrado: {path}\nVerifique o caminho selecionado.",
        "access_denied": "Não é possível acessar: {path}\nVerifique se o arquivo não está aberto em outro lugar e se pode ser lido.",
        "esptool_run": "Executando esptool: {args}",
        "exfat_yes": "sim",
        "exfat_no": "não",
    },
    "ko": {
        "title": "NX2 Local Updater Windows + ESP32-S3",
        "subtitle": "Windows PC + ESP32-S3로 Switch 2를 로컬 업데이트 (23.0.1)",
        "menu_language": "언어",
        "menu_view": "보기",
        "menu_maximize": "최대화",
        "menu_restore": "복원",
        "menu_zoom": "화면 배율",
        "step1": "1. 펌웨어 검증",
        "step2": "2. ESP32에 쓰기",
        "step3": "3. 전송 시작",
        "card_device": "기기",
        "card_files": "파일 / 폴더",
        "card_actions": "실행",
        "card_log": "로그",
        "card_guide": "Switch 2에서의 조작 순서",
        "port": "ESP32 COM 포트",
        "rescan": "다시 검색",
        "prod_keys": "prod.keys (Switch 1)",
        "nx1_fw": "Switch 1 FW 덤프 폴더",
        "nx2_fw_dir": "Switch 2 23.0.1 폴더",
        "pc_server_dir": "PC_SERVER 폴더",
        "browse": "찾아보기…",
        "note_pc_server": "[중요] 이 앱에는 PC_SERVER가 포함되어 있지 않습니다. AIO NX2 Local Updater v1.0.1을 구해 그 안의 PC_SERVER 폴더를 선택하세요.\nprod.keys, Switch 1 덤프, Switch 2 펌웨어도 직접 준비해야 합니다 (포함되지 않습니다).",
        "nickname": "닉네임",
        "carrier": "캐리어 게임",
        "carrier_mk8d": "마리오 카트 8 디럭스",
        "carrier_odyssey": "슈퍼 마리오 오디세이",
        "carrier_botw": "젤다의 전설 브레스 오브 더 와일드",
        "carrier_minecraft": "Minecraft",
        "carrier_civ7": "Civilization VII",
        "carrier_custom": "사용자 지정 (수동 입력)",
        "carrier_tid": "title_id",
        "carrier_app_version": "version",
        "carrier_display_version": "표시 버전",
        "carrier_note_confirmed": "알려진 프리셋 (NX2 성공 보고의 config.ini 값). 마리오 카트는 PC 경로에서 검증된 version 0 / 3.0.4를 사용합니다.",
        "carrier_note_unconfirmed": "title_id는 알려져 있지만 (출처: {source}), version/표시 버전은 NX2에서 확인되지 않았습니다. 샘플 값이 입력되어 있으니 필요하면 수동으로 수정하세요.",
        "carrier_note_custom": "title_id / version / 표시 버전을 수동으로 입력하세요 (예: 0x0100152000022000 / 0x40000 / 4.0.1).",
        "carrier_invalid_title": "캐리어 설정이 올바르지 않습니다",
        "carrier_invalid": "캐리어 설정을 확인하세요:\n{msg}",
        "channel": "채널",
        "validate": "펌웨어 검증",
        "flash": "ESP32에 쓰기",
        "start": "전송 시작",
        "stop": "중지",
        "status_fw_ng": "● 미검증: 먼저 펌웨어를 검증하세요",
        "status_fw_ok": "● 검증 완료: ESP32에 쓸 수 있습니다",
        "status_flash_ng": "● 미기록: 전송 전에 ESP32에 쓰세요.\n(세션마다 1회 필요, 이미 썼어도 필요)",
        "status_flash_ok": "● 쓰기 완료: 전송을 시작할 수 있습니다",
        "pick_prod_keys": "prod.keys 선택",
        "pick_folder": "폴더 선택",
        "all_files": "모든 파일",
        "delivering": "전송 중… {pct}%",
        "delivering_rate": "전송 중… {pct}% ({mib} MiB, {rate} MiB/s, 약 {eta}분 남음)",
        "verifying_pct": "펌웨어 검증 중… {pct}% ({done}/{total} 파일)",
        "verifying_done": "검증 완료 100%",
        "verify_failed_label": "검증 실패",
        "flashing": "ESP32에 쓰는 중…",
        "flashing_pct": "ESP32에 쓰는 중… {pct}%",
        "flash_done_label": "쓰기 완료 100%",
        "flash_failed_label": "쓰기 실패",
        "deps_missing_title": "의존 라이브러리가 없습니다",
        "deps_missing_log": "의존 라이브러리 없음: {pkgs}",
        "port_scan_failed": "포트 검색 실패: {e} (pyserial 확인)",
        "uart_excluded": "(UART CH343 {names} 제외. 실험 중에는 UART 케이블을 뽑으세요.)",
        "preflight_failed_title": "사전 확인 실패",
        "preflight_ng": "사전 확인 실패:\n{msg}",
        "missing_input_title": "입력 누락",
        "validate_missing": "PC_SERVER 폴더와 23.0.1 폴더를 선택하세요.",
        "validate_ok": "검증 완료: 펌웨어 폴더가 올바릅니다.",
        "validate_ng": "검증 실패:\n{msg}",
        "validate_failed_title": "펌웨어 검증 실패",
        "validate_failed_body": "검증에 실패했습니다.\n\n{msg}",
        "port_not_selected_title": "포트 미선택",
        "port_not_selected": "ESP32-S3 COM 포트가 선택되지 않았습니다.",
        "flash_bins_missing_title": "펌웨어 바이너리가 없습니다",
        "flash_bins_missing": "app/firmware_bins/에 다음 파일이 없습니다:\n{missing}\n\nfirmware/build/ 출력 (bootloader/bootloader.bin, partition_table/partition-table.bin, nx2_esp32_radio.bin)을 복사하세요. firmware_bins/README.md를 참고하세요.",
        "flash_confirm_title": "쓰기 확인",
        "flash_confirm": "{port}의 ESP32-S3에 펌웨어를 씁니다.\nUART 케이블이 뽑혀 있나요?",
        "flash_done": "쓰기 완료. RST 버튼으로 정상 부팅하세요.",
        "flash_done_title": "쓰기 완료",
        "flash_done_dialog": "ESP32 쓰기가 완료되었습니다.\n\n자동 리셋을 시도했지만, 확실히 하기 위해 보드의 RST (EN) 버튼을 눌러 정상 부팅하고 몇 초 기다린 뒤 전송을 시작하세요.\n(쓰기 직후에는 다운로드 모드 상태일 수 있어 HELLO가 시간 초과될 수 있습니다.)",
        "flash_auto_reset": "자동 리셋 시도: {result}",
        "hello_failed_title": "ESP32가 응답하지 않습니다",
        "hello_failed_rst": "ESP32가 HELLO에 응답하지 않았습니다 (재시도 완료).\n\n보드의 RST (EN) 버튼을 눌러 정상 부팅하고 몇 초 기다린 뒤 전송을 다시 시작하세요. UART 쪽 케이블은 뽑은 상태로 유지하세요.",
        "flash_failed": "쓰기 실패 (종료 코드 {rc}). BOOT를 누른 채 RST를 눌러 다운로드 모드로 들어가 다시 시도하세요.",
        "esptool_start_failed": "esptool을 시작할 수 없습니다: {e} (pip install esptool 확인)",
        "esptool_not_bundled": "esptool이 포함되어 있지 않습니다: {e}. 다시 빌드해야 합니다 (app/build_windows.bat).",
        "esptool_error": "esptool 오류: {e}",
        "start_missing": "포트, prod.keys, Switch 1 덤프, 23.0.1 폴더, PC_SERVER 폴더를 모두 선택하세요.",
        "checking": "펌웨어 확인 중…",
        "precheck_log": "전송 전 확인 중 (폴더 검증만, ESP32/Switch 2에 아무것도 보내지 않음)…",
        "precheck_ng": "전송 전 확인 실패:\n{msg}",
        "precheck_failed_label": "확인 실패 (전송 시작 안 함)",
        "precheck_failed_title": "펌웨어 확인 실패",
        "precheck_failed_body": "확인에 실패해 전송을 시작할 수 없습니다.\n\n이유: {reason}\n\nESP32/Switch 2에 아무것도 보내지 않았습니다.",
        "start_confirm_title": "전송 시작 확인",
        "cancelled_log": "전송을 취소했습니다. ESP32/Switch 2에 아무것도 보내지 않았습니다.",
        "cancelled_label": "취소했습니다.",
        "preparing": "전송 준비 중…",
        "waiting_join": "대기 중: Switch 2에서 \"{nickname}\"을(를) 선택해 참가하세요.",
        "guide_steps": "1. 이 앱에서 \"전송 시작\"을 누르고 확인 대화상자에서 확인을 클릭\n2. Switch 2 HOME 메뉴에서 \"{carrier}\" 아이콘을 선택하고 + 버튼을 누르기 (게임은 시작하지 않음)\n3. \"소프트웨어 업데이트\" -> \"가까운 사람과 버전 맞추기\" 선택\n4. 그룹 \"{nickname}\"을(를) 선택해 참가\n5. 업데이트 확인이 나타나면 Switch 2에서 승인\n6. 전송 중에는 USB 케이블과 전원을 뽑지 않기 (Switch 2는 오프라인 유지)",
        "guide_status_idle": "전송 시작을 누르면 Switch 2에서의 조작 순서가 여기에 표시됩니다.",
        "guide_status_waiting": "● 대기 중 — 아래 순서대로 Switch 2에서 그룹에 참가하세요.",
        "guide_status_joined": "● Switch 2가 그룹에 참가했습니다 — 업데이트 확인을 본체에서 승인하세요.",
        "guide_status_transferring": "● 전송 중 — USB 케이블과 전원을 뽑지 마세요.",
        "guide_status_finalizing": "● 전송 완료 — 본체가 업데이트를 확정 중입니다. 중지하지 말고 기다리세요.",
        "guide_status_done": "● 전송 완료 — Switch 2 화면을 확인하세요.",
        "guide_status_stopped": "● 중지했습니다.",
        "stats_failed": "통계 실패: {e}",
        "delivery_error": "전송 오류:\n{msg}",
        "delivery_done": "전송 완료. Switch 2 화면을 확인하세요.",
        "delivery_finalizing": "전송 100% — 본체 확정 대기 중입니다. 중지하지 마세요…",
        "delivery_log_file": "전송 로그 파일: {path}",
        "delivery_log_saved": "전송 로그를 저장했습니다: {path} (도움이 필요하면 이 파일을 보내세요)",
        "delivery_log_failed": "전송 로그 파일을 만들 수 없습니다 (전송은 계속됩니다): {e}",
        "stopped": "중지했습니다.",
        "stop_requested": "중지 요청을 받았습니다…",
        "confirm_body": "Switch 2 펌웨어 확인 결과\n- 폴더: {fw_dir}\n- 파일 수: {file_count} (메타 {meta_count})\n- 총 크기: {total_mib:.1f} MiB\n- SystemUpdate 버전: 0x{ver:08x}\n- 전송 모드: {mode_line}\n- exFAT: {exfat}\n- SHA-256 검증: OK (전송 파일 일치)\n- 예상 전송 시간: {eta}\n- COM 포트: {port}\n- 닉네임: {nickname}\n- 채널: {channel}\n- 캐리어: {carrier} (title_id {carrier_tid} / version {carrier_app_version} / {carrier_display_version})\n\n- Switch 2는 오프라인으로 유지하세요\n- 전송 중 USB 케이블을 뽑지 마세요\n- 업데이트는 Switch 2 본체에서 승인하세요\n\n[시작 후 Switch 2에서]\n1. 이 앱에서 \"전송 시작\"을 누르고 이 확인 대화상자에서 확인을 클릭\n2. Switch 2 HOME 메뉴에서 \"{carrier}\" 아이콘을 선택하고 + 버튼을 누르기 (게임은 시작하지 않음)\n3. \"소프트웨어 업데이트\" -> \"가까운 사람과 버전 맞추기\" 선택\n4. 그룹 \"{nickname}\"을(를) 선택해 참가\n5. 업데이트 확인이 나타나면 Switch 2에서 승인\n6. 전송 중에는 USB 케이블과 전원을 뽑지 않기\n\n전송을 시작하시겠습니까?\n(취소하면 ESP32/Switch 2에 아무것도 보내지 않습니다.)",
        "confirm_mode_firmware": "펌웨어 업데이트 (23.0.1 전체)",
        "eta_range": "{lo:.0f}-{hi:.0f}분",
        "port_detected": "ESP32-S3 감지 (네이티브 USB): {device}",
        "port_multiple": "ESP32-S3 보드가 여러 개 발견되었습니다. 사용할 포트를 선택하세요: {names}",
        "port_not_found": "ESP32-S3를 찾을 수 없습니다. 네이티브 USB USB-C 소켓 (BOOT/IO0 쪽)에 케이블을 꽂고 UART 케이블을 뽑은 뒤 다시 검색하세요. 그래도 나타나지 않으면 BOOT 버튼을 누른 채 케이블을 꽂으세요.",
        "port_uart_only": " (UART CH343 {names} 감지됨, 하지만 그쪽은 사용할 수 없습니다.)",
        "deps_missing_frozen": "필요한 라이브러리가 없습니다: {pkgs}\n\nexe에 포함되어야 할 라이브러리를 찾을 수 없습니다. exe를 다시 빌드하세요 (app/build_windows.bat).",
        "deps_missing_dev": "필요한 라이브러리가 없습니다: {pkgs}\n\n이 앱을 실행하는 Python에 설치하세요. PowerShell에서 실행한 뒤 재시작하세요:\n\n    \"{exe}\" -m pip install {pkgs_space}\n\n다른 Python에 설치해도 도움이 되지 않습니다.",
        "pc_server_not_found": "PC_SERVER 폴더를 찾을 수 없습니다: {path}\nAIO 패키지 안의 PC_SERVER 폴더를 선택하세요.",
        "pc_server_incomplete": "PC_SERVER 폴더가 불완전합니다.\n선택한 폴더: {path}\n없는 파일: {missing}\n\nAIO 폴더가 아닌 PC_SERVER 폴더 자체를 선택하세요 (예: ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "pc_server_nested_hint": "\n\n이 폴더가 맞는 것 같습니다: {path}",
        "pc_module_failed": "PC_SERVER 모듈 {name}.py을(를) 불러올 수 없습니다 ({e}).\nPC_SERVER 폴더 선택을 확인하세요 (AIO 폴더가 아닌 PC_SERVER 폴더 자체, 예: ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER).",
        "module_not_found": "모듈을 찾을 수 없습니다: {e}\n의존성을 설치하고 재시작하세요:\n    \"{exe}\" -m pip install pyserial cryptography",
        "file_not_found": "파일을 찾을 수 없습니다: {path}\n선택한 경로를 확인하세요.",
        "access_denied": "접근할 수 없습니다: {path}\n파일이 다른 곳에서 열려 있지 않고 읽을 수 있는지 확인하세요.",
        "esptool_run": "esptool 실행 중: {args}",
        "exfat_yes": "예",
        "exfat_no": "아니요",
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

    detected is "ja"/"es"/"zh"/"pt"/"ko" for those systems, else
    "en".  The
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
        primary = langid & 0x3FF
        detected = {0x11: "ja", 0x0A: "es", 0x04: "zh",
                    0x16: "pt", 0x12: "ko"}.get(
            primary, "en")
        return f"Windows LANGID 0x{langid:04x} -> {detected}", detected
    if locale_name is None:
        try:
            locale_name = locale.getlocale()[0] or ""
        except Exception:
            locale_name = ""
    name = (locale_name or "").lower()
    if name.startswith(("ja", "japanese")):
        detected = "ja"
    elif name.startswith(("es", "spanish")):
        detected = "es"
    elif name.startswith(("zh", "chinese")):
        detected = "zh"
    elif name.startswith(("pt", "portuguese")):
        detected = "pt"
    elif name.startswith(("ko", "korean")):
        detected = "ko"
    else:
        detected = "en"
    return f"locale {locale_name or '(none)'} -> {detected}", detected


def detect_language(saved=None, langid=None, locale_name=None) -> str:
    """Saved choice wins; else system ja/es/zh/pt/ko, else en.

    langid/locale_name are injectable for tests. Primary language
    ids: 0x11 Japanese, 0x0A Spanish, 0x04 Chinese,
    0x16 Portuguese, 0x12 Korean.
    """
    if saved in LANGUAGES:
        return saved
    return system_language_info(langid, locale_name)[1]
