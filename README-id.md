# SIBERNET — SIBERIN Network Explorer

<div align="center">

![Lisensi](https://img.shields.io/badge/lisensi-GPL%20v2-blue.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![GTK4](https://img.shields.io/badge/gtk4-libadwaita-green.svg)
![Platform](https://img.shields.io/badge/platform-Ubuntu%20%7C%20Debian%20%7C%20deepin-orange.svg)
![Status](https://img.shields.io/badge/status-aktif-brightgreen.svg)

**SIBERIN Network Explorer — suite analisis jaringan GTK4 yang komprehensif dan modern untuk sistem Linux berbasis Debian.**

[⬇️ Unduh Rilis Terbaru](https://github.com/SIBERIN/SIBERNET/releases/latest) &nbsp;·&nbsp;
[🇬🇧 Read in English](README.md) &nbsp;·&nbsp;
[Laporkan Bug](https://github.com/SIBERIN/SIBERNET/issues) &nbsp;·&nbsp;
[Ajukan Fitur](https://github.com/SIBERIN/SIBERNET/issues)

</div>

---

> **Atribusi:** SIBERNET berawal sebagai hard fork dari
> [big-network-info](https://github.com/biglinux/big-network-info) oleh **Tim BigLinux**.
> Backend, struktur paket, dan fitur-fiturnya telah dirombak total sehingga SIBERNET kini
> merupakan proyek mandiri yang tidak lagi kompatibel dengan kode sumber aslinya.
> Kredit penuh diberikan kepada Tim BigLinux atas karya awal mereka.
> Proyek ini dirilis di bawah **GNU General Public License v2.0** yang sama.
> Lihat [LICENSE](LICENSE) untuk teks lisensi lengkap.

---

## Tangkapan Layar

<div align="center">

| Layar Selamat Datang | Diagnostik Jaringan |
|---|---|
| ![Layar Selamat Datang](screenshots/welcome.png) | ![Diagnostik Jaringan](screenshots/diagnostics.png) |

| Penemuan Perangkat | Detail Perangkat & Layanan |
|---|---|
| ![Penemuan Perangkat](screenshots/find-devices.png) | ![Detail Perangkat & Layanan](screenshots/find-devices1.png) |

| Klien Aktif & Vendor | Analisis WiFi |
|---|---|
| ![Klien Aktif & Vendor](screenshots/find-devices2.png) | ![Analisis WiFi](screenshots/wifi-analyzer.png) |

| Kotak Alat Jaringan | Pengaturan |
|---|---|
| ![Kotak Alat Jaringan](screenshots/tools.png) | ![Pengaturan](screenshots/settings.png) |

| Laporan PDF — Ringkasan Pemindaian | Laporan PDF — Analitik Jaringan |
|---|---|
| ![Laporan PDF — Ringkasan Pemindaian](screenshots/network-scan-report.png) | ![Laporan PDF — Analitik Jaringan](screenshots/network-scan-report1.png) |

</div>

---

## Instalasi Cepat

```bash
# Unduh dan instal paket .deb terbaru
wget https://github.com/SIBERIN/SIBERNET/releases/latest/download/sibernet_1.0.0_all.deb
sudo apt install ./sibernet_1.0.0_all.deb
```

> **Tips:** Selalu ambil rilis terbaru dari [halaman Releases](https://github.com/SIBERIN/SIBERNET/releases/latest)
> untuk mendapatkan fitur dan perbaikan terkini.

---

## Daftar Isi

- [Instalasi Cepat](#instalasi-cepat)
- [Tentang SIBERNET](#tentang-sibernet)
- [Fitur Unggulan](#fitur-unggulan)
- [Persyaratan Sistem](#persyaratan-sistem)
- [Instalasi](#instalasi)
- [Menjalankan Aplikasi](#menjalankan-aplikasi)
- [Dukungan Bahasa](#dukungan-bahasa)
- [Konfigurasi](#konfigurasi)
- [Membangun Paket .deb](#membangun-paket-deb)
- [Lisensi & Atribusi](#lisensi--atribusi)
- [Penulis & Branding](#penulis--branding)

---

## Tentang SIBERNET

**SIBERNET** (SIBERIN Network Explorer) adalah alat analisis jaringan yang komprehensif dan ramah
pengguna, dibangun dengan **GTK4** dan **LibAdwaita**. Dirancang dan diporting khusus untuk
**Ubuntu**, **Debian**, dan **deepin**, menggantikan semua dependensi Arch-Linux dengan padanan
Debian/Ubuntu standar dan didistribusikan sebagai paket `.deb`.

Selain kemampuan eksplorasi jaringan inti, SIBERNET dilengkapi dengan **Monitor Koneksi Aktif**
dengan highlighting lalu lintas mencurigakan secara real-time, ekspor log sekali klik (TXT/CSV),
dan panel **Analisis Routing & DNS** terintegrasi — menjadikannya alat respons pertama yang
andal untuk forensik jaringan dan administrasi sistem.

---

## Fitur Unggulan

### Diagnostik Jaringan
- Uji status antarmuka, konektivitas tautan, konfigurasi IP, gateway, dan DNS
- Deteksi IP eksternal (IPv4 & IPv6)
- Eksekusi langkah paralel untuk hasil yang cepat
- Ekspor laporan diagnostik lengkap ke **PDF**

### Penemuan Perangkat
- Temukan host aktif melalui Ping, ARP, dan probe TCP
- Resolusi nama host via DNS dan Avahi/mDNS
- Pencarian vendor alamat MAC (via database OUI `arp-scan`)
- Buka layanan langsung: HTTP/S → browser, SSH → terminal, SMB/FTP → pengelola file
- Ekspor hasil pemindaian ke **PDF**

### Analisis WiFi
- Pemindaian real-time jaringan WiFi sekitar
- Peta utilisasi kanal dengan indikator kemacetan
- Tampilan kekuatan sinyal, pita frekuensi, dan protokol keamanan

### Monitor Koneksi Aktif *(baru di SIBERNET)*
- Tampilan real-time semua koneksi **TCP/UDP** aktif (didukung `ss`)
- Menampilkan: protokol · status · alamat lokal · alamat remote · nama proses & PID
- **Highlighting lalu lintas mencurigakan**: menandai koneksi di port berisiko (misal 4444,
  6667, 31337) dan pola tidak biasa (Recv-Q tinggi, banjir koneksi dari satu IP)
- Auto-refresh yang dapat dikonfigurasi (default: 2 detik)
- Ekspor snapshot koneksi saat ini ke **TXT** atau **CSV** dengan satu klik

### Analisis Routing & DNS *(baru di SIBERNET)*
- Tabel routing IP lengkap (`ip route show`)
- Konfigurasi resolver DNS (`/etc/resolv.conf` + `resolvectl status`)
- Salin ke clipboard dan ekspor teks biasa

### Kotak Alat Jaringan *(19 utilitas)*
- **Ping**, **Traceroute**, **MTR** — analisis konektivitas dan jalur
- **Port Scanner**, **Nmap** — penemuan host dan layanan
- **DNS Lookup**, **Whois**, **GeoIP** — intelijen domain dan IP
- **IP Route Lookup** — lacak keputusan routing untuk IP tujuan tertentu
- **ARP Table**, **mDNS Browser** — visibilitas jaringan lokal
- **Bandwidth Monitor**, **Socket Stats** — metrik lalu lintas dan koneksi langsung
- **Network Interfaces**, **WOL Sender** — info antarmuka dan Wake-on-LAN
- **HTTP Headers**, **SSL Certificate** — inspeksi web dan keamanan
- **IP/CIDR Calculator** — perencanaan dan rincian subnet
- **Speed Test** — uji kecepatan internet dengan output terminal langsung

### Konfigurasi & Layanan Kustom
- Kelola definisi layanan/port kustom: tambah, edit, hapus, impor/ekspor JSON
- Sesuaikan parameter pemindaian: timeout, jumlah thread, percobaan ulang
- Pengaturan tersimpan di `~/.config/sibernet/config.json`

---

## Persyaratan Sistem

### Sistem yang Didukung

| Distribusi | Versi Minimum |
|---|---|
| Ubuntu | 22.04 LTS (Jammy) |
| Debian | 12 (Bookworm) |
| deepin | 23 |

### Paket Sistem

```
gir1.2-gtk-4.0    gir1.2-adw-1
python3-gi        python3-gi-cairo
python3-netifaces python3-requests  python3-reportlab
iproute2          net-tools
avahi-daemon      avahi-utils
arp-scan          xdg-utils
konsole           (atau gnome-terminal / xterm untuk SSH)
```

---

## Instalasi

### Pilihan A — Instal paket .deb *(direkomendasikan)*

1. Kunjungi [**halaman Releases**](https://github.com/SIBERIN/SIBERNET/releases/latest) dan unduh
   file `sibernet_X.Y.Z_all.deb` terbaru.
2. Instal menggunakan `apt` (secara otomatis menyelesaikan semua dependensi):

```bash
# Ganti X.Y.Z dengan versi yang Anda unduh
sudo apt install ./sibernet_X.Y.Z_all.deb
```

Atau unduh dan instal sekaligus:

```bash
wget https://github.com/SIBERIN/SIBERNET/releases/latest/download/sibernet_1.0.0_all.deb
sudo apt install ./sibernet_1.0.0_all.deb
```

### Pilihan B — Bangun dari sumber

```bash
# 1. Clone repositori
git clone https://github.com/SIBERIN/SIBERNET.git
cd SIBERNET

# 2. Dependensi sistem
sudo apt update
sudo apt install -y \
    gir1.2-gtk-4.0 gir1.2-adw-1 \
    python3-gi python3-gi-cairo \
    python3-netifaces python3-requests python3-reportlab \
    iproute2 net-tools avahi-daemon avahi-utils \
    arp-scan nmap mtr-tiny speedtest-cli xdg-utils

# 3. Instal
chmod +x install.sh
sudo ./install.sh
```

### Pilihan C — Jalankan tanpa menginstal *(pengembangan)*

```bash
git clone https://github.com/SIBERIN/SIBERNET.git
cd SIBERNET
pip install --user netifaces requests reportlab PyGObject
python -m sibernet
```

---

## Menjalankan Aplikasi

Setelah instalasi, temukan **SIBERNET** di menu aplikasi atau jalankan:

```bash
sibernet
```

---

## Dukungan Bahasa

SIBERNET mendukung **Bahasa Indonesia** dan **Bahasa Inggris**.

| Bahasa | Kode | Deteksi |
|---|---|---|
| Bahasa Indonesia | `id` | `LANG=id_ID.*` |
| English | `en` | Fallback / locale selain `id` |

Bahasa **dideteksi otomatis** dari locale sistem. Paksa bahasa tertentu saat peluncuran:

```bash
LANG=id_ID.UTF-8 sibernet   # paksa Bahasa Indonesia
LANG=en_US.UTF-8 sibernet   # paksa Bahasa Inggris
```

Anda juga dapat mengganti bahasa dari dalam aplikasi: **Pengaturan → Bahasa**.

---

## Konfigurasi

```
~/.config/sibernet/config.json
```

Dikelola sepenuhnya melalui tab **Pengaturan** — tidak perlu pengeditan manual.

---

## Membangun Paket .deb

```bash
# Instal alat build
sudo apt install -y dpkg-dev fakeroot

# Build
chmod +x build-deb.sh
./build-deb.sh
# → menghasilkan sibernet_1.0.0_all.deb di direktori proyek
```

---

## Lisensi & Atribusi

**Lisensi:** GNU General Public License v2.0

| | |
|---|---|
| **Proyek asli** | [big-network-info](https://github.com/biglinux/big-network-info) oleh Tim BigLinux |
| **SIBERNET** | Hak Cipta © 2026 SIBERIN — [github.com/SIBERIN](https://github.com/SIBERIN) |
| **Developer** | [JackTekno](https://github.com/JackTekno) — zaky@siberin.id |

SIBERNET adalah hard fork mandiri. Backend, tooling, dan struktur paket telah dirombak
sepenuhnya untuk ekosistem Debian/Ubuntu/deepin. Semua karya baru adalah hak cipta © 2026 SIBERIN,
dirilis di bawah lisensi GPL v2.0 yang sama. Pemberitahuan hak cipta asli dan atribusi kepada
Tim BigLinux dipertahankan sepenuhnya.

Lihat [LICENSE](LICENSE) untuk teks lisensi lengkap.

---

## Penulis & Branding

### SIBERIN (Organisasi)

| Bidang | Nilai |
|---|---|
| **Website** | [siberin.id](https://siberin.id) |
| **Email** | halo@siberin.id |
| **GitHub** | [github.com/SIBERIN](https://github.com/SIBERIN) |
| **Repositori** | [SIBERIN/SIBERNET](https://github.com/SIBERIN/SIBERNET) |
| **Hak Cipta** | © 2026 SIBERIN |

### JackTekno (Developer)

| Bidang | Nilai |
|---|---|
| **GitHub** | [github.com/JackTekno](https://github.com/JackTekno) |
| **Email** | zaky@siberin.id |

### Proyek

| Bidang | Nilai |
|---|---|
| **Lisensi** | GNU GPL v2.0 |
| **Proyek asal** | [big-network-info](https://github.com/biglinux/big-network-info) oleh Tim BigLinux |

---

<div align="center">
Dibuat dengan ❤️ untuk komunitas Debian/Ubuntu oleh
<a href="https://github.com/JackTekno">JackTekno</a> /
<a href="https://siberin.id">SIBERIN</a>
&nbsp;·&nbsp;
<a href="README.md">🇬🇧 English Version</a>
</div>
