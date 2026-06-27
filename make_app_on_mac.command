#!/bin/bash
set -e

cd "$(dirname "$0")"

echo "AR488 Utility.app を作成します..."

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 が見つかりません。GitHub Actions方式を使うか、Python 3をインストールしてください。"
  exit 1
fi

python3 -m pip install --upgrade pip
python3 -m pip install pyserial pyinstaller

python3 -m PyInstaller \
  --windowed \
  --name "AR488 Utility" \
  --clean \
  --noconfirm \
  ar488_utility.py

echo ""
echo "完了: dist/AR488 Utility.app"
