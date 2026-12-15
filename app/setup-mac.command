#!/bin/bash
# Grabbit one-time setup for macOS (run by Grabbit.app on first launch).
# Installs Homebrew, Python, ffmpeg and Deno, then Grabbit's own parts.

APP="$1"   # path to Grabbit.app, to reopen it when done
SUPPORT="$HOME/Library/Application Support/Grabbit"
say_() { printf '\n  %s\n' "$*"; }
finish() { printf '\n'; read -r -p "  Press Return to close this window..." _; exit "${1:-0}"; }

clear
say_ "Setting up Grabbit (one time only)."
say_ "This can take 5-15 minutes. Keep this window open."

# ---------- Homebrew ----------
load_brew() {
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    if [ -x "$b" ]; then eval "$("$b" shellenv)"; return 0; fi
  done
  return 1
}
if ! load_brew; then
  say_ "Installing Homebrew. It will ask for your Mac password (typing shows nothing - that's normal)."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  if ! load_brew; then
    say_ "Homebrew could not be installed. See https://brew.sh, then open Grabbit again."
    finish 1
  fi
fi

# ---------- Python, ffmpeg, Deno ----------
PREFIX="$(brew --prefix)"
missing=()
[ -x "$PREFIX/bin/python3" ] || missing+=(python)
command -v ffmpeg >/dev/null 2>&1 || missing+=(ffmpeg)
command -v deno   >/dev/null 2>&1 || missing+=(deno)
if [ ${#missing[@]} -gt 0 ]; then
  say_ "Installing: ${missing[*]} ..."
  # "yes |" answers Homebrew's "Do you want to proceed? [y/n]" question.
  yes | brew install "${missing[@]}" || say_ "Some installs failed - continuing anyway."
fi
PY3="$PREFIX/bin/python3"
[ -x "$PY3" ] || PY3="$(command -v python3)"
if [ -z "$PY3" ]; then
  say_ "Python is missing. Install it from https://www.python.org/downloads/ and open Grabbit again."
  finish 1
fi

# ---------- Grabbit's own Python environment ----------
mkdir -p "$SUPPORT"
if [ -x "$SUPPORT/venv/bin/python" ] && ! "$SUPPORT/venv/bin/python" -c "" >/dev/null 2>&1; then
  rm -rf "$SUPPORT/venv"   # broken after a Python upgrade: rebuild it
fi
if [ ! -x "$SUPPORT/venv/bin/python" ]; then
  "$PY3" -m venv "$SUPPORT/venv" || { say_ "Could not create Grabbit's Python environment."; finish 1; }
fi
say_ "Installing Grabbit's parts (yt-dlp, app window)..."
if ! "$SUPPORT/venv/bin/python" -m pip install -U -q --disable-pip-version-check \
     "yt-dlp[default,curl-cffi]" pywebview; then
  say_ "Could not install Grabbit's parts. Check your internet connection and open Grabbit again."
  finish 1
fi

say_ "All set! Opening Grabbit..."
[ -n "$APP" ] && open "$APP"
sleep 2
say_ "You can close this window."
finish 0
