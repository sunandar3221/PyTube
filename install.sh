#!/usr/bin/env sh
# PyTube Installer - Linux, macOS, dan Android (Termux)
#
# Memeriksa/memasang Python 3.9+, pip, venv, FFmpeg, dan yt-dlp.
# Jalankan:  chmod +x install.sh && ./install.sh
#
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"

if [ -t 1 ]; then
    C_RESET=$(printf '\033[0m')
    C_CYAN=$(printf '\033[36m')
    C_GREEN=$(printf '\033[32m')
    C_YELLOW=$(printf '\033[33m')
    C_RED=$(printf '\033[31m')
else
    C_RESET=
    C_CYAN=
    C_GREEN=
    C_YELLOW=
    C_RED=
fi

info() { printf '\n%s==> %s%s\n' "$C_CYAN" "$*" "$C_RESET"; }
ok() { printf '  %s[OK]%s %s\n' "$C_GREEN" "$C_RESET" "$*"; }
warn() { printf '  %s[!]%s %s\n' "$C_YELLOW" "$C_RESET" "$*"; }
fail() { printf '  %s[X]%s %s\n' "$C_RED" "$C_RESET" "$*" >&2; }

as_root() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        fail "Perintah ini membutuhkan root atau sudo."
        exit 1
    fi
}

# --------------------------------------------------------------------------
# Deteksi platform
# --------------------------------------------------------------------------
UNAME=$(uname -s)
case "$UNAME" in
    Linux*) OS=linux ;;
    Darwin*) OS=macos ;;
    MINGW*|MSYS*|CYGWIN*)
        fail "Windows terdeteksi. Gunakan install.ps1:"
        printf '  powershell -ExecutionPolicy Bypass -File .\\install.ps1\n'
        exit 1
        ;;
    *)
        fail "Sistem operasi tidak didukung: $UNAME"
        exit 1
        ;;
esac

PLATFORM=$OS
if [ -n "${TERMUX_VERSION:-}" ] || [ "${PREFIX:-}" = "/data/data/com.termux/files/usr" ]; then
    PLATFORM=termux
fi

printf '\nPyTube Installer - %s\n' "$PLATFORM"
printf 'Folder proyek: %s\n' "$ROOT"

# --------------------------------------------------------------------------
# Pemasangan paket sistem
# --------------------------------------------------------------------------
install_linux_packages() {
    info "Memasang Python, pip, venv, FFmpeg (+ Tkinter bila tersedia)..."
    if command -v apt-get >/dev/null 2>&1; then
        as_root env DEBIAN_FRONTEND=noninteractive apt-get update -y
        as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y \
            python3 python3-pip python3-venv ffmpeg
        as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y python3-tk \
            || warn "Tkinter (GUI) tidak terpasang; CLI tetap bisa digunakan."
    elif command -v dnf >/dev/null 2>&1; then
        as_root dnf install -y python3 python3-pip ffmpeg \
            || as_root dnf install -y python3 python3-pip ffmpeg-free \
            || { fail "Gagal memasang FFmpeg. Aktifkan repo RPM Fusion."; exit 1; }
        as_root dnf install -y python3-tkinter \
            || warn "Tkinter (GUI) tidak terpasang; CLI tetap bisa digunakan."
    elif command -v yum >/dev/null 2>&1; then
        as_root yum install -y python3 python3-pip ffmpeg
        as_root yum install -y python3-tkinter \
            || warn "Tkinter (GUI) tidak terpasang; CLI tetap bisa digunakan."
    elif command -v pacman >/dev/null 2>&1; then
        as_root pacman -Sy --needed --noconfirm python python-pip ffmpeg tk
    elif command -v zypper >/dev/null 2>&1; then
        as_root zypper --non-interactive install python3 python3-pip ffmpeg
        as_root zypper --non-interactive install python3-tk \
            || warn "Tkinter (GUI) tidak terpasang; CLI tetap bisa digunakan."
    elif command -v apk >/dev/null 2>&1; then
        as_root apk add --no-cache python3 py3-pip ffmpeg
        warn "Di Alpine, GUI membutuhkan Tkinter dari repo tambahan; CLI tetap bisa."
    else
        fail "Package manager tidak dikenali."
        printf '  Pasang manual: python3, pip, venv, dan ffmpeg.\n'
        exit 1
    fi
}

install_termux_packages() {
    info "Memasang Python dan FFmpeg via Termux pkg..."
    pkg update -y
    pkg install -y python ffmpeg
    python -m ensurepip --upgrade >/dev/null 2>&1 || true
}

install_macos_packages() {
    info "Memasang Python dan FFmpeg via Homebrew..."
    if ! command -v brew >/dev/null 2>&1; then
        fail "Homebrew tidak ditemukan. Pasang dari https://brew.sh lalu jalankan ulang."
        exit 1
    fi
    brew install python ffmpeg
    brew install python-tk 2>/dev/null \
        || warn "Tkinter (GUI) tidak terpasang; CLI tetap bisa digunakan."
}

PY=
if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
fi

need_packages=0
if [ -z "$PY" ]; then
    need_packages=1
else
    if ! "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
        need_packages=1
    fi
    if ! "$PY" -c 'import ensurepip' >/dev/null 2>&1 && [ "$PLATFORM" != "termux" ]; then
        need_packages=1
    fi
fi
if ! command -v ffmpeg >/dev/null 2>&1; then
    need_packages=1
fi

if [ "$need_packages" -eq 1 ]; then
    case "$PLATFORM" in
        termux) install_termux_packages ;;
        macos) install_macos_packages ;;
        linux) install_linux_packages ;;
    esac
else
    ok "Python, pip, venv, dan FFmpeg sudah tersedia."
fi

# --------------------------------------------------------------------------
# Validasi
# --------------------------------------------------------------------------
if command -v python3 >/dev/null 2>&1; then
    PY=python3
elif command -v python >/dev/null 2>&1; then
    PY=python
else
    fail "Python tidak ditemukan setelah instalasi."
    exit 1
fi

if ! "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
    fail "Python 3.9+ dibutuhkan."
    exit 1
fi
PY_VERSION=$("$PY" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')
ok "Python $PY_VERSION ($PY)"

if ! command -v ffmpeg >/dev/null 2>&1; then
    fail "FFmpeg tidak ditemukan. Pasang manual lalu jalankan ulang skrip ini."
    exit 1
fi
FFMPEG_VERSION=$(ffmpeg -version 2>/dev/null | head -n 1)
ok "$FFMPEG_VERSION"

# --------------------------------------------------------------------------
# Virtual environment + yt-dlp
# --------------------------------------------------------------------------
info "Menyiapkan virtual environment (.venv)..."
VENV="$ROOT/.venv"
if [ ! -x "$VENV/bin/python" ]; then
    if ! "$PY" -m venv "$VENV"; then
        fail "Gagal membuat virtual environment."
        if [ "$PLATFORM" = "termux" ]; then
            printf '  Termux: pkg install python && python -m ensurepip --upgrade\n'
        else
            printf '  Debian/Ubuntu: sudo apt install python3-venv\n'
        fi
        exit 1
    fi
fi
ok "Virtual environment siap."

info "Memasang / memperbarui yt-dlp..."
"$VENV/bin/python" -m pip install --upgrade --disable-pip-version-check pip >/dev/null
if ! "$VENV/bin/python" -m pip install --upgrade --disable-pip-version-check \
        -r "$ROOT/requirements.txt"; then
    fail "Gagal memasang yt-dlp."
    exit 1
fi
YTDLP_VERSION=$("$VENV/bin/python" -c 'import yt_dlp; print(yt_dlp.version.__version__)')
ok "yt-dlp $YTDLP_VERSION"

if "$VENV/bin/python" -c 'import tkinter' >/dev/null 2>&1; then
    HAS_TK=1
    ok "Tkinter tersedia (GUI bisa dijalankan)."
else
    HAS_TK=0
    if [ "$PLATFORM" = "termux" ]; then
        warn "Tkinter tidak tersedia di Termux; gunakan versi CLI."
    else
        warn "Tkinter tidak tersedia; GUI tidak bisa dijalankan. CLI tetap berfungsi."
        printf '  Debian/Ubuntu: sudo apt install python3-tk\n'
    fi
fi

# --------------------------------------------------------------------------
# Ringkasan
# --------------------------------------------------------------------------
printf '\n%sSelesai! PyTube siap digunakan.%s\n' "$C_GREEN" "$C_RESET"
printf '  CLI : ./.venv/bin/python pytube.py "URL"\n'
printf '  MP3 : ./.venv/bin/python pytube.py "URL" --audio\n'
if [ "$HAS_TK" -eq 1 ]; then
    printf '  GUI : ./.venv/bin/python pytube_gui.py\n'
fi

if [ "$PLATFORM" = termux ]; then
    warn "Android/Termux: gunakan versi CLI. GUI membutuhkan lingkungan X11/desktop."
    printf '  Tips: termux-setup-storage, lalu simpan ke /sdcard/Download/PyTube dengan -o\n'
fi

exit 0
