# 🎮 DodgeBall Arena

Proyek ini adalah game multiplayer **DodgeBall Arena 1v1** real-time dengan arsitektur **Hybrid TCP + UDP** client-server. Game ini mendukung dua jenis client sekaligus: desktop client berbasis **Pygame** dan web client berbasis **HTML5 Canvas** yang terhubung via WebSocket gateway.

Versi ini telah dioptimalkan agar tidak bergantung pada framework FastAPI, melainkan menggunakan HTTP Server bawaan Python dan pustaka `websockets` ringan sebagai jembatan (bridge) komunikasi. Game ini juga memiliki fitur **Instant Restart** tanpa perlu mematikan server.

---

## 🚀 Fitur Utama

### ⚡ Arsitektur Hybrid TCP + UDP
Mengadopsi protokol komunikasi yang optimal untuk game multiplayer:
- **TCP (Transmission Control Protocol)**: Digunakan untuk data/event kritis yang memerlukan keandalan tinggi seperti registrasi pemain, status kesiapan (*lobby ready*), inisialisasi arena, penggunaan skill (*dash* dan *throw*), status game over, serta request restart.
- **UDP (User Datagram Protocol)**: Digunakan untuk pengiriman data state game secara berkala (posisi pemain, koordinat bola, durasi efek) pada kecepatan tinggi (60 FPS) demi pergerakan yang mulus tanpa lag.

### 🕹️ Gameplay Mekanik Dinamis
- **Lobby System**: Transisi state permainan dari fase `waiting` (menunggu pemain), `lobby` (fase bersiap), `playing` (bermain), hingga `gameover` (perhitungan pemenang).
- **Throw Skill**: Melempar bola ke arah kursor mouse (aim). Bola akan memantul pada dinding arena hingga **4 kali** sebelum hancur. Cooldown skill: `1.0 detik`.
- **Dash Skill**: Melakukan teleportasi instan sejauh `110 piksel` ke arah pergerakan terakhir untuk menghindari bola lawan. Cooldown skill: `3.0 detik`.
- **Sistem HP & Kebal**: Pemain dibekali maksimal `5 HP`. Kena hit bola mengurangi 1 HP. Jika memiliki efek Shield, hantaman bola akan ditangkis tanpa mengurangi HP.

### 🔋 Power-up Arena
Setiap **8 detik** (maksimum 3 aktif di arena sekaligus), power-up akan muncul secara acak di arena:
- 🟩 **Heal (H)**: Menambah `+1 HP` pemain (maksimum 5 HP).
- 🟦 **Speed Boost (S)**: Meningkatkan kecepatan gerak sebesar `1.55x` selama `5.0 detik`.
- 🟪 **Shield (P)**: Memberikan pelindung yang menahan satu kali hantaman bola musuh.

### 🔄 Instant Match Restart
Setelah pertandingan berakhir (*Game Over*):
- Pemain cukup menekan tombol restart (`R` pada keyboard atau tombol GUI).
- Jika kedua pemain menyetujui, posisi pemain, HP, bola, dan power-up akan di-reset otomatis kembali ke fase lobby.
- **Server tidak perlu di-restart**, meminimalisir delay setup game berikutnya.

---

## 🔌 Detail Port Jaringan

- **Game Server (TCP)**: `5000` (Koneksi kontrol)
- **Game Server (UDP)**: `5001` (Koneksi update posisi)
- **Web Server HTTP**: `8000` (Akses web client)
- **WebSocket Gateway**: `8765` (Jembatan browser ke Game Server)
- **UDP Local Pygame**: `5002` & `5003` (atau port kosong lainnya)
- **UDP Local Web**: `5010` (Default untuk client web)

---

## 🛠️ Instalasi & Persyaratan

Pastikan komputer Anda sudah terpasang **Python 3.7+**.

### 1. Pygame Client (Desktop)
Dibutuhkan oleh `client.py` untuk menjalankan grafis game secara lokal:
```bash
pip install pygame
```

### 2. Web Server (Browser)
Dibutuhkan oleh `web_server.py` untuk mengelola server web dan bridge WebSocket:
```bash
pip install websockets
```

---

## 🏁 Cara Menjalankan Game

Jalankan server dan client menggunakan beberapa tab/jendela terminal terpisah:

### Langkah 1: Jalankan Game Server
Buka terminal pertama dan jalankan server utama game:
```bash
python server.py
```

### Langkah 2: Jalankan Client (Pilih salah satu atau campur)

#### Opsi A: Menggunakan Pygame Client (Desktop GUI)
Buka terminal kedua dan jalankan client pertama:
```bash
python client.py
```
*(Anda akan diminta memasukkan IP server [default: `127.0.0.1`] dan UDP port lokal [default: `5002` untuk Player 1 dan `5003` untuk Player 2]).*

#### Opsi B: Menggunakan Web Client (Browser)
Buka terminal ketiga dan jalankan server jembatan web:
```bash
python web_server.py
```
Setelah berjalan, buka browser kesayangan Anda dan akses alamat berikut:
```text
http://127.0.0.1:8000
```
Klik tombol **Connect** pada halaman web untuk bergabung ke arena.

---

## 🎮 Kontrol Permainan

Baik Pygame Client maupun Web Client menggunakan kontrol keyboard & mouse yang sama:

| Aksi | Tombol Keyboard / Mouse | Detail |
| :--- | :--- | :--- |
| **Bergerak** | `W`/`A`/`S`/`D` atau Tombol Panah (`↑`/`←`/`↓`/`→`) | Mengendalikan arah jalan karakter |
| **Lempar Bola** | `Klik Kiri Mouse` di dalam arena | Melempar bola ke titik koordinat kursor |
| **Dash (Skill)** | Tombol `Shift` (Kiri / Kanan) | Melesat instan ke arah pergerakan terakhir |
| **Ready / Restart** | Tombol `R` atau Tombol `Ready / Restart` di Web | Bersiap di lobby / Menyetujui ulang permainan |
| **Keluar** | Tombol `Q` (Khusus Pygame Client) | Menutup window game |

---

## 📂 Struktur Berkas
- [server.py](file:///Users/farizalfisaputra/Documents/VSC/Pemrograman_Kuliah/SEM4/KOMDAT/dodgeball_restart_no_fastapi/server.py): Logika game loop utama (60 FPS), manajemen koneksi sockets, hit collision bola, dan spawning power-ups.
- [client.py](file:///Users/farizalfisaputra/Documents/VSC/Pemrograman_Kuliah/SEM4/KOMDAT/dodgeball_restart_no_fastapi/client.py): Desktop GUI client yang merender arena menggunakan Pygame.
- [web_server.py](file:///Users/farizalfisaputra/Documents/VSC/Pemrograman_Kuliah/SEM4/KOMDAT/dodgeball_restart_no_fastapi/web_server.py): Web server HTTP port 8000 yang menyajikan UI client interaktif dan bridge WebSocket port 8765.
