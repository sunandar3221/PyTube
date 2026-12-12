# PyTube

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)

Aplikasi pengunduh YouTube dengan **dua versi**: antarmuka grafis (GUI) dan command line (CLI). Mendukung video hingga **Full HD 1080p / 4K 2160p** serta audio **MP3 hingga 320 kbps**.

Dibangun di atas [yt-dlp](https://github.com/yt-dlp/yt-dlp) dan **FFmpeg**, sehingga video dan audio digabung tanpa penurunan kualitas.

## Dua Versi

| Versi | File | Jalankan |
| --- | --- | --- |
| **GUI** (jendela) | `pytube_gui.py` | `pythonw pytube_gui.py` atau `pytube_gui.bat` |
| **CLI** (terminal) | `pytube.py` | `python pytube.py "URL"` atau `pytube.bat "URL"` |

Keduanya memakai mesin unduh yang sama: `pytube.py` sebagai inti, `pytube_gui.py` sebagai antarmuka.

![Tampilan PyTube GUI](docs/gui.png)

## Fitur

- Video 360p, 480p, 720p, **1080p (Full HD)**, 1440p, dan **2160p (4K)**
- Prioritas MP4/H.264 + AAC agar kompatibel dengan pemutar apa pun
- Audio **MP3 128/192/256/320 kbps**
- Progress bar real-time (persentase, kecepatan, ukuran, ETA)
- Dukungan video tunggal, Shorts, dan playlist
- Opsional sematkan thumbnail dan metadata
- Dukungan cookies untuk video privat/usia/bot-check
- Nama file otomatis dirapikan dan aman untuk Windows
- GUI: tempel URL, pilih format, unduh, batalkan, buka folder — semua dari satu jendela

## Prasyarat

1. **Python 3.9+**
2. **FFmpeg** — wajib untuk menggabungkan video Full HD (DASH) dan konversi MP3
3. **yt-dlp** — dipasang lewat pip

### Instalasi FFmpeg

| OS | Perintah |
| --- | --- |
| Windows | `winget install Gyan.FFmpeg` |
| macOS | `brew install ffmpeg` |
| Linux (Debian/Ubuntu) | `sudo apt install ffmpeg` |

> Setelah instalasi FFmpeg di Windows, buka terminal baru agar PATH diperbarui.
> PyTube juga mendeteksi otomatis instalasi FFmpeg dari WinGet.

## Instalasi

```bash
cd C:\Users\wellkops\PyTube
pip install -r requirements.txt
```

## Versi GUI

Jalankan:

```bat
pytube_gui.bat
```

atau:

```bash
python pytube_gui.py
```

Langkah pemakaian:

1. Tempel URL YouTube (tombol **Tempel** atau Ctrl+V).
2. Pilih **Video MP4** atau **Audio MP3**.
3. Pilih kualitas video (default **1080p Full HD**) atau bitrate MP3 (default **320 kbps**).
4. Pilih folder simpan bila perlu.
5. Opsional: centang **Playlist**, **Thumbnail**, **Metadata**, atau pilih file **Cookies**.
6. Klik **Unduh**. Progress, kecepatan, dan ETA tampil langsung.
7. Setelah selesai, klik **Buka Folder**.

Tombol **Batal** menghentikan unduhan yang sedang berjalan.

## Versi CLI

### Unduh video (default Full HD 1080p)

```bash
python pytube.py "https://youtu.be/VIDEO_ID"
```

### Pilih kualitas

```bash
python pytube.py "https://youtu.be/VIDEO_ID" -q 720p
python pytube.py "https://youtu.be/VIDEO_ID" -q 2160p   # 4K
```

### Unduh MP3 320 kbps

```bash
python pytube.py "https://youtu.be/VIDEO_ID" --audio
python pytube.py "https://youtu.be/VIDEO_ID" -a -b 192
```

### Lihat format yang tersedia

```bash
python pytube.py "https://youtu.be/VIDEO_ID" --list-formats
```

### Unduh playlist

```bash
python pytube.py "https://www.youtube.com/playlist?list=PLAYLIST_ID" --playlist -q 720p
```

### Mode interaktif

```bash
python pytube.py
```

### Opsi CLI lengkap

| Opsi | Keterangan |
| --- | --- |
| `-a, --audio` | Unduh audio lalu konversi ke MP3 |
| `-q, --quality` | Resolusi maksimum: `2160p`, `1440p`, `1080p` (default), `720p`, `480p`, `360p` |
| `-b, --bitrate` | Bitrate MP3: `128`, `192`, `256`, `320` (default) |
| `-o, --output` | Folder hasil unduhan (default `~/Downloads/PyTube`) |
| `--playlist` | Unduh seluruh isi playlist |
| `--list-formats` | Tampilkan format yang tersedia lalu keluar |
| `--cookies FILE` | File `cookies.txt` untuk video privat/usia/bot-check |
| `--proxy URL` | Gunakan proxy, mis. `http://127.0.0.1:8080` |
| `--ffmpeg-location PATH` | Lokasi FFmpeg jika tidak terdeteksi otomatis |
| `--embed-thumbnail` | Sematkan thumbnail ke file hasil |
| `--embed-metadata` | Sematkan metadata (judul, artis, dsb.) |
| `--force` | Timpa file yang sudah ada |
| `-i, --interactive` | Paksa mode interaktif |
| `-v, --version` | Tampilkan versi |

## Struktur Proyek

```
PyTube/
├── pytube.py          # mesin unduh + CLI
├── pytube_gui.py      # antarmuka GUI (Tkinter)
├── pytube.bat         # launcher CLI Windows
├── pytube_gui.bat     # launcher GUI Windows
├── requirements.txt   # dependensi Python
├── docs/
│   └── gui.png        # tangkapan layar GUI
└── README.md
```

## Troubleshooting

**"YouTube meminta verifikasi (login / bukan bot)"**
YouTube terkadang memblokir unduhan otomatis. Ekspor cookies dari browser memakai ekstensi *Get cookies.txt LOCALLY*, lalu:

- CLI: `python pytube.py "URL" --cookies cookies.txt`
- GUI: klik **Cookies...** dan pilih file tersebut.

**FFmpeg tidak ditemukan**
Pasang FFmpeg lalu buka terminal baru. Untuk CLI, jika tetap tidak terdeteksi:

```bash
python pytube.py "URL" --ffmpeg-location "C:\path\ke\ffmpeg\bin"
```

**Video privat / khusus member**
Gunakan cookies dari akun yang memiliki akses.

**Kualitas tidak sampai 1080p**
Video sumbernya memang tidak menyediakan 1080p. Cek dengan `--list-formats` di CLI.

## Lisensi

Proyek ini dirilis di bawah [MIT License](LICENSE) © 2026 sunandar3221.

## Catatan

Gunakan aplikasi ini hanya untuk mengunduh konten yang Anda miliki haknya atau yang diizinkan oleh pemilik konten. Patuhi Ketentuan Layanan YouTube dan hukum hak cipta yang berlaku.
