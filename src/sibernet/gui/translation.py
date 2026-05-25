
import os
import locale as _locale

LANG_EN = "en"
LANG_ID = "id"

_SUPPORTED = {LANG_EN, LANG_ID}
_current_lang: str = LANG_EN

# Indonesian translations — every UI string in the application.
# Keys are the canonical English strings used throughout the source code.
_ID: dict[str, str] = {
    # App name is intentionally not translated — always shown as "SIBERNET — SIBERIN Network Explorer"
    "Diagnostics":  "Diagnostik",
    "Find Devices": "Temukan Perangkat",
    "WiFi Analyzer": "Analisis WiFi",
    "Connections":  "Koneksi",
    "Tools":        "Alat",
    "Settings":     "Pengaturan",
    "Language":     "Bahasa",
    "Menu": "Menu",
    "Show Welcome Screen": "Tampilkan Layar Sambutan",
    "About": "Tentang",
    "Quit": "Keluar",
    "OK": "OK",
    "Cancel": "Batal",
    "Connect": "Hubungkan",
    "← Back": "← Kembali",
    "Copy All": "Salin Semua",
    "Export PDF": "Ekspor PDF",
    "Run Again": "Jalankan Lagi",
    "Start Diagnostics": "Mulai Diagnostik",
    "Start Scan": "Mulai Pemindaian",
    "Open File": "Buka File",
    "Refresh": "Segarkan",
    "Export TXT": "Ekspor TXT",
    "Export CSV": "Ekspor CSV",
    "Copy": "Salin",
    "Close": "Tutup",
    "Save": "Simpan",
    "Apply": "Terapkan",
    "Stop": "Hentikan",
    "Clear output": "Bersihkan output",
    "Run": "Jalankan",
    "Scan": "Pindai",
    "Lookup": "Cari",
    "Browse": "Jelajahi",
    "Test": "Uji",
    "Quickly check network for common issues.":
        "Periksa jaringan untuk masalah umum secara cepat.",
    "Analyzing your network connection step by step":
        "Menganalisis koneksi jaringan Anda langkah demi langkah",
    "Preparing diagnostics...": "Mempersiapkan diagnostik...",
    "Running...": "Berjalan...",
    "Waiting...": "Menunggu...",
    "Running: ": "Berjalan: ",
    "Completed: ": "Selesai: ",
    "Failed: ": "Gagal: ",
    "tests": "pengujian",
    "✗ Failed": "✗ Gagal",
    "⚠ Warning": "⚠ Peringatan",
    "✓ All diagnostics completed successfully!":
        "✓ Semua diagnostik berhasil diselesaikan!",
    "✓ Completed with ": "✓ Diselesaikan dengan ",
    "warning(s)": "peringatan",
    "✗ Completed with": "✗ Diselesaikan dengan",
    "failure(s)": "kegagalan",
    "All checks passed! Your network is healthy 😊":
        "Semua pemeriksaan lulus! Jaringan Anda sehat 😊",
    "Completed with ": "Diselesaikan dengan ",
    "warning(s). Network looks okay.": "peringatan. Jaringan tampak normal.",
    " issue(s) detected. Review steps below.":
        " masalah terdeteksi. Tinjau langkah-langkah di bawah.",
    "Copy step details": "Salin detail langkah",
    "Scan your network to find devices and services.":
        "Pindai jaringan Anda untuk menemukan perangkat dan layanan.",
    "Network Range": "Rentang Jaringan",
    "Please enter a network range to scan":
        "Silakan masukkan rentang jaringan untuk dipindai",
    "Scan failed": "Pemindaian gagal",
    "Username:": "Nama Pengguna:",
    "Enter username (e.g., root, admin, pi)":
        "Masukkan nama pengguna (misalnya root, admin, pi)",
    "Connection Type:": "Jenis Koneksi:",
    "SSH Terminal (command line access)": "Terminal SSH (akses baris perintah)",
    "SFTP Files (file manager access)": "File SFTP (akses pengelola file)",
    "Failed to open service": "Gagal membuka layanan",
    "Failed to open SSH terminal": "Gagal membuka terminal SSH",
    "Failed to open SFTP": "Gagal membuka SFTP",
    "Save PDF Report": "Simpan Laporan PDF",
    "Save Diagnostics PDF Report": "Simpan Laporan PDF Diagnostik",
    "Export Successful": "Ekspor Berhasil",
    "PDF report saved to": "Laporan PDF disimpan ke",
    "Diagnostics report saved to:": "Laporan diagnostik disimpan ke:",
    "PDF files": "File PDF",
    "Failed to export PDF": "Gagal mengekspor PDF",
    "Failed to save PDF": "Gagal menyimpan PDF",
    "Failed to save file": "Gagal menyimpan file",
    "Failed to open PDF": "Gagal membuka PDF",
    "No diagnostics results to export":
        "Tidak ada hasil diagnostik untuk diekspor",
    "Active Connections": "Koneksi Aktif",
    "Routing Table": "Tabel Routing",
    "DNS Configuration": "Konfigurasi DNS",
    "Protocol": "Protokol",
    "State": "Status",
    "Local Address": "Alamat Lokal",
    "Remote Address": "Alamat Remote",
    "Process": "Proses",
    "Recv-Q": "Antrean Terima",
    "Send-Q": "Antrean Kirim",
    "Risk": "Risiko",
    "SUSPICIOUS": "MENCURIGAKAN",
    "NORMAL": "NORMAL",
    "HIGH RECV-Q": "ANTREAN TERIMA TINGGI",
    "FLOOD RISK": "RISIKO BANJIR",
    "No active connections found.": "Tidak ada koneksi aktif ditemukan.",
    "Auto-refresh: ": "Auto-segarkan: ",
    "on": "aktif",
    "off": "nonaktif",
    "Connections snapshot exported to:": "Snapshot koneksi diekspor ke:",
    "Export connection log": "Ekspor log koneksi",
    "Text files": "File teks",
    "CSV files": "File CSV",
    "Failed to export connection log": "Gagal mengekspor log koneksi",
    "Loading connections...": "Memuat koneksi...",
    "Loading routing table...": "Memuat tabel routing...",
    "Loading DNS configuration...": "Memuat konfigurasi DNS...",
    "No routing information available.":
        "Tidak ada informasi routing yang tersedia.",
    "No DNS configuration found.": "Tidak ada konfigurasi DNS ditemukan.",
    "Routing table exported to:": "Tabel routing diekspor ke:",
    "Failed to export routing table": "Gagal mengekspor tabel routing",
    "Error": "Kesalahan",
    "Warning": "Peringatan",
    "Information": "Informasi",
    "List Network Devices": "Daftar Perangkat Jaringan",
    "Discovering available network interfaces":
        "Menemukan antarmuka jaringan yang tersedia",
    "Ensure network hardware is properly installed and recognized by the system":
        "Pastikan perangkat keras jaringan terpasang dan dikenali sistem dengan benar",
    "Check Interface Status": "Periksa Status Antarmuka",
    "Verifying network interfaces are active":
        "Memverifikasi antarmuka jaringan aktif",
    "Enable network interfaces or check hardware connections":
        "Aktifkan antarmuka jaringan atau periksa koneksi perangkat keras",
    "Check Link Status": "Periksa Status Tautan",
    "Verifying physical/wireless connection":
        "Memverifikasi koneksi fisik/nirkabel",
    "Check cable connections or WiFi association":
        "Periksa koneksi kabel atau asosiasi WiFi",
    "Check IP Configuration": "Periksa Konfigurasi IP",
    "Verifying IP address assignment": "Memverifikasi penetapan alamat IP",
    "Configure IP address manually or check DHCP server":
        "Konfigurasikan alamat IP secara manual atau periksa server DHCP",
    "Check Default Gateway": "Periksa Gateway Default",
    "Verifying default gateway configuration":
        "Memverifikasi konfigurasi gateway default",
    "Verify router is accessible and routing is configured":
        "Verifikasi router dapat diakses dan routing dikonfigurasi",
    "Check DNS Configuration": "Periksa Konfigurasi DNS",
    "Verifying DNS server settings": "Memverifikasi pengaturan server DNS",
    "Check /etc/resolv.conf or network manager DNS settings":
        "Periksa /etc/resolv.conf atau pengaturan DNS network manager",
    "Test DNS Resolution": "Uji Resolusi DNS",
    "Testing hostname resolution": "Menguji resolusi nama host",
    "Check DNS server connectivity and configuration":
        "Periksa konektivitas dan konfigurasi server DNS",
    "Ping Default Gateway": "Ping Gateway Default",
    "Testing connectivity to gateway": "Menguji konektivitas ke gateway",
    "Check physical network connection or router status":
        "Periksa koneksi jaringan fisik atau status router",
    "Test Internet Connectivity": "Uji Konektivitas Internet",
    "Testing connection to internet": "Menguji koneksi ke internet",
    "Check ISP connection or firewall settings":
        "Periksa koneksi ISP atau pengaturan firewall",
    "Get External IP": "Dapatkan IP Eksternal",
    "Retrieving external IP address": "Mengambil alamat IP eksternal",
    "Check internet connection or external IP service":
        "Periksa koneksi internet atau layanan IP eksternal",
    "Network scanner with modern GTK4 interface":
        "Pemindai jaringan dengan antarmuka GTK4 modern",
    # Tool names intentionally kept in English (not translated) per SIBERIN style guide.
    "Network Tools":        "Alat Jaringan",
    "Search tools…":        "Cari alat…",
    "Connectivity":         "Konektivitas",
    "Discovery":            "Penemuan",
    "DNS & Web":            "DNS & Web",
    "Routing":              "Routing",
    "Interfaces":           "Antarmuka",
    "Calculator":           "Kalkulator",
    # Tool button labels
    "Trace":             "Lacak",
    "Fetch":             "Ambil",
    "Inspect":           "Periksa",
    "Show":              "Tampilkan",
    "Start":             "Mulai",
    "Calculate":         "Hitung",
    "Send Magic Packet": "Kirim Magic Packet",
    # Placeholder strings
    "Enter a hostname or IP address.":
        "Masukkan nama host atau alamat IP.",
    "Enter a host, IP, or CIDR range.":
        "Masukkan host, IP, atau rentang CIDR.",
    "Enter a destination IP address.":
        "Masukkan alamat IP tujuan.",
    "Enter a hostname or IP to scan.":
        "Masukkan nama host atau IP untuk dipindai.",
    "Enter a domain name or IP address.":
        "Masukkan nama domain atau alamat IP.",
    "Enter a domain or IP address.":
        "Masukkan domain atau alamat IP.",
    "Enter a hostname.":
        "Masukkan nama host.",
    "Enter an IP address.":
        "Masukkan alamat IP.",
    "Enter a MAC address.":
        "Masukkan alamat MAC.",
    "Enter a URL.":
        "Masukkan URL.",
    "Enter a CIDR notation.":
        "Masukkan notasi CIDR.",
    "Network Diagnostics":  "Diagnostik Jaringan",
    "Device Discovery":     "Penemuan Perangkat",
    "Connection Monitor":   "Monitor Koneksi",
    "Routing & DNS":        "Routing & DNS",
    "Export Reports":       "Ekspor Laporan",
    "Custom Services":      "Layanan Kustom",
    "Anomaly Detection":    "Deteksi Anomali",
    "Test internet, DNS, gateway, and link status step by step":
        "Uji internet, DNS, gateway, dan status tautan langkah demi langkah",
    "Find all live hosts, services, and MAC vendors on your LAN":
        "Temukan semua host aktif, layanan, dan vendor MAC di LAN Anda",
    "Real-time channel map, signal strength, and security info":
        "Peta kanal real-time, kekuatan sinyal, dan informasi keamanan",
    "Live TCP/UDP socket list with suspicious-traffic highlighting":
        "Daftar soket TCP/UDP langsung dengan sorotan lalu lintas mencurigakan",
    "Ping, Traceroute, Port Scan, DNS Lookup, Bandwidth & more":
        "Ping, Traceroute, Pemindai Port, Pencarian DNS, Bandwidth & lainnya",
    "Full routing table and DNS resolver configuration viewer":
        "Tampilan tabel routing lengkap dan konfigurasi resolver DNS",
    "Save results to PDF, TXT, or CSV with one click":
        "Simpan hasil ke PDF, TXT, atau CSV dengan satu klik",
    "Define custom ports and protocols for targeted scanning":
        "Tentukan port dan protokol kustom untuk pemindaian terarah",
    "Auto-flag suspicious connections on risky or unusual ports":
        "Tandai otomatis koneksi mencurigakan di port berisiko atau tidak biasa",
    "Show this welcome screen on startup":
        "Tampilkan layar sambutan ini saat mulai",
    "Welcome to SIBERNET": "Selamat Datang di SIBERNET",
    "Don't show on startup": "Jangan tampilkan saat mulai",
    "Show this welcome screen on startup":
        "Tampilkan layar sambutan ini saat mulai",
    "Let's Start": "Mulai",
    "Get Started":  "Mulai",
    "English": "Inggris",
    "Indonesian": "Indonesia",
    "Select language": "Pilih bahasa",
    "Scan Timeout (seconds)": "Timeout Pemindaian (detik)",
    "Scan Threads": "Thread Pemindaian",
    "Ping Timeout (seconds)": "Timeout Ping (detik)",
    "Discovery Threads": "Thread Penemuan",
    "Custom Services": "Layanan Kustom",
    "Add Service": "Tambah Layanan",
    "Edit Service": "Edit Layanan",
    "Remove Service": "Hapus Layanan",
    "Import Services": "Impor Layanan",
    "Export Services": "Ekspor Layanan",
}

# Public API

def _detect_language() -> str:
    for env_var in ("SIBERNET_LANG", "LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        val = os.environ.get(env_var, "")
        if val.lower().startswith("id"):
            return LANG_ID
    try:
        loc = _locale.getlocale()[0] or ""
        if loc.lower().startswith("id"):
            return LANG_ID
    except Exception:
        pass
    return LANG_EN

def set_language(lang_code: str) -> None:
    global _current_lang
    if lang_code in _SUPPORTED:
        _current_lang = lang_code

def get_language() -> str:
    return _current_lang

def _(text: str) -> str:
    if _current_lang == LANG_ID:
        return _ID.get(text, text)
    return text

# Initialise on import
_current_lang = _detect_language()
