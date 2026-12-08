# Clip Convert

Local YouTube downloader (Flask + yt-dlp).

## Setup (Debian/Ubuntu/Chromebook Linux terminal)
    bash setup.sh      # one time
    bash run.sh        # then open http://localhost:5000

## Keep it working
YouTube changes often. If downloads suddenly fail, update yt-dlp:
    ./venv/bin/pip install -U "yt-dlp[default]"

## Troubleshooting
- "Sign in to confirm you're not a bot": export cookies.txt from a logged-in
  browser and run:  CLIP_COOKIES_FILE=/path/to/cookies.txt bash run.sh
- Page won't open from Chrome OS: run  HOST=0.0.0.0 bash run.sh
- Merge errors: make sure ffmpeg is installed (ffmpeg -version).

## Hosting (Render + Docker)
1. Push this repo to GitHub (keep it private).
2. Render → New → Blueprint → pick the repo. `render.yaml` builds the Dockerfile
   (FFmpeg + Deno included) and generates `APP_PASSWORD`.
3. Open the service URL; log in with any username and the password from
   Render → Environment.

Known limit: YouTube often blocks datacenter IPs ("Sign in to confirm you're not a
bot"). If that happens, set CLIP_COOKIES_FILE to a cookies.txt (Render secret file),
or run it at home and expose it with a tunnel (Cloudflare Tunnel / Tailscale) instead.
