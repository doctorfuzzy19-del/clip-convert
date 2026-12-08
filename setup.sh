#!/usr/bin/env bash
# One-time setup for Debian/Ubuntu (incl. the Chromebook Linux terminal).
set -e
cd "$(dirname "$0")"

echo "==> Installing system packages (asks for your password)..."
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip ffmpeg curl unzip

if ! command -v deno >/dev/null 2>&1 && [ ! -x "$HOME/.deno/bin/deno" ]; then
  echo "==> Installing Deno (JS runtime yt-dlp needs for YouTube)..."
  curl -fsSL https://deno.land/install.sh | sh -s -- -y
fi

echo "==> Creating virtual environment and installing Python packages..."
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -U -r requirements.txt

echo
echo "Done. Start the app with:  bash run.sh"
