# AR488 Utility for macOS

Windows版 `AR488 Utility.exe` は WPF / .NET Framework 4.7.2 の Windows GUI アプリだったため、macOSで動くように Python/Tkinter + pyserial で作り直した版です。

## 機能

- macOS のシリアルポート一覧表示 (`/dev/cu.usbserial-*`, `/dev/cu.usbmodem*` など)
- Baud rate / read timeout / write timeout / RTS / handshake 設定
- AR488 コマンド送信
- `++ver`, `++addr`, `++read` のクイック送信
- 受信ログ表示
- CSVエクスポート

## 開発実行

```bash
cd ar488-utility-macos
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 ar488_utility.py
```

## macOS `.app` を作る

macOS上で次を実行してください。

```bash
cd ar488-utility-macos
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
pyinstaller --windowed --name "AR488 Utility" ar488_utility.py
```

生成物:

```text
dist/AR488 Utility.app
```

## 注意

- この環境はLinuxなので、ここではmacOS用 `.app` バイナリを直接ビルドできません。
- Apple Silicon / Intel Mac のどちらでも、ビルドしたMac上のPythonアーキテクチャに合わせた `.app` が作られます。
- 初回起動時に Gatekeeper で止まる場合は、Finderで右クリック → 開く、または署名/公証を行ってください。
