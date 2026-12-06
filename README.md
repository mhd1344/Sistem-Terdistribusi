# Replikasi Server Konversi Dua Arah MQTT dan CoAP

Repositori ini berisi implementasi tugas project kelompok mata kuliah **Sistem Terdistribusi** untuk membangun server konversi dua arah (*bidirectional conversion server*) antara protokol **MQTT** dan **CoAP** di atas jaringan IP konvensional menggunakan Docker dan Python.

Proyek ini mereplikasi gagasan utama interoperabilitas lapisan aplikasi dari artikel acuan tanpa menggunakan arsitektur SDN (OpenFlow, RYU, Mininet, maupun Open vSwitch):

> F. D. S. Sumadi, A. E. Minarno, L. Syafa'ah, dan M. Irfan, *"Enabling seamless communication over several IoT messaging protocols in OpenFlow network,"* TELKOMNIKA, vol. 19, no. 5, hlm. 1544-1552, 2021. DOI: `10.12928/TELKOMNIKA.v19i5.20412`

---

## Arsitektur dan Pemetaan Jaringan

Sistem dijalankan di atas jaringan Docker bridge `iot-net` (`172.28.0.0/16`) dengan 6 peran logis yang terpisah:

| Komponen | Alamat IP / Port | Protokol | Fungsi |
| :--- | :--- | :--- | :--- |
| `mqtt-broker` (Mosquitto) | `172.28.0.10:1883` | TCP | Menerima pesan publish dan meneruskannya ke subscriber |
| `coap-server` | `172.28.0.11:5683` | UDP | Menyediakan resource `/data` (`POST` & `GET`) dan menyimpan data terbaru |
| `conversion-server` | `172.28.0.12` | TCP & UDP | Menerjemahkan pesan MQTT <-> CoAP, deduplikasi ID, dan logging CPU/RAM (`psutil`) |
| `mqtt-subscriber` | `172.28.0.13` | TCP | Berlangganan topik `iot/coap_to_mqtt` dan mencatat *end-to-end delay* |
| MQTT Publisher (`run_experiment.py`) | Host -> `127.0.0.1:1883` | TCP | Pengirim beban uji otomatis arah MQTT -> CoAP |
| CoAP Client (`run_experiment.py`) | Host -> `127.0.0.1:5683` | UDP | Pengirim `POST` arah CoAP -> MQTT dan verifikasi `GET` |

### Alur Komunikasi
1. **MQTT -> CoAP (Event-Driven):** Publisher mengirim pesan JSON ke topik `iot/mqtt_to_coap` (QoS 1) -> Broker meneruskan ke Conversion Server -> Conversion Server langsung meneruskan via CoAP `POST` ke `/data` dengan ID dan payload yang sama.
2. **CoAP -> MQTT (Polling 1 Detik + Deduplikasi):** CoAP Client mengirim `POST` ke `/data` -> Conversion Server melakukan polling `GET` setiap 1 detik -> mengecek himpunan `processed_coap_ids` agar pesan yang sama tidak dikirim ulang -> memublikasikan pesan baru ke topik `iot/coap_to_mqtt`.

---

## Struktur Direktori

```text
project-mqtt-coap/
├── docker-compose.yml      # Konfigurasi jaringan iot-net dan 4 container layanan
├── Dockerfile              # Image Python 3.12 untuk layanan CoAP, Conversion, dan Subscriber
├── mosquitto.conf          # Konfigurasi Mosquitto (port 1883, allow_anonymous)
├── requirements.txt        # Dependensi Python (paho-mqtt, aiocoap, psutil, pandas, matplotlib)
├── coap_server.py          # Server CoAP resource /data
├── conversion_server.py    # Server konversi dua arah + monitoring resource psutil
├── mqtt_subscriber.py      # Penerima topik iot/coap_to_mqtt + pencatat E2E delay
├── mqtt_publisher.py       # Skrip uji kirim tunggal sisi MQTT
├── coap_client.py          # Skrip uji GET/POST tunggal sisi CoAP
├── run_experiment.py       # Skrip otomasi pengujian 10 & 20 pesan/detik
├── plot_results.py         # Pengolah CSV ringkasan metrik dan grafik per menit
└── results/                # Output CSV mentah, ringkasan_metrik.csv, daftar_id_hilang.txt, dan plots/
```

---

## Prasyarat

* Docker & Docker Compose
* Python 3.10 atau lebih baru (untuk menjalankan skrip pengujian dan plotting di host)

Instal dependensi Python di lingkungan lokal:

```bash
pip install -r requirements.txt
```

---

## Cara Menjalankan

### 1. Menjalankan Seluruh Layanan Container

```bash
docker compose up --build -d
```

Pastikan keempat container berjalan dan port `1883/tcp` serta `5683/udp` sudah terbuka:

```bash
docker ps
```

### 2. Menjalankan Eksperimen Otomatis

Pengujian dilakukan selama 10 menit (`600` detik) per skenario dengan payload JSON sebesar `1 KB` (dipilih agar aman dari batas MTU UDP tanpa fragmentasi OS). Jalankan keempat perintah berikut secara bergantian:

```bash
# MQTT -> CoAP (10 msg/s)
python run_experiment.py --direction m2c --rate 10 --duration 600 --payload-kb 1

# MQTT -> CoAP (20 msg/s)
python run_experiment.py --direction m2c --rate 20 --duration 600 --payload-kb 1

# CoAP -> MQTT (10 msg/s)
python run_experiment.py --direction c2m --rate 10 --duration 600 --payload-kb 1

# CoAP -> MQTT (20 msg/s)
python run_experiment.py --direction c2m --rate 20 --duration 600 --payload-kb 1
```

### 3. Mengolah Metrik dan Grafik

Setelah keempat skenario selesai, jalankan skrip berikut untuk menghasilkan `results/ringkasan_metrik.csv`, `results/daftar_id_hilang.txt`, dan seluruh grafik PNG di `results/plots/`:

```bash
python plot_results.py
```

---

## Ringkasan Hasil Eksperimen

Pengujian dijalankan pada perangkat dengan prosesor **AMD Ryzen 7 7840HS** dan **RAM 15,19 GB**:

| Skenario | Dikirim | Diterima | Keberhasilan (%) | Loss (%) | Delay Konversi (s) | Delay E2E (s) | CPU Rerata / P95 (%) | Memori Rerata (MB) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `MQTT_to_CoAP_10msg` | 6.000 | 6.000 | 100,00 | 0,00 | 0,002488 | 0,113298 | 2,20 / 3,00 | 29,18 |
| `MQTT_to_CoAP_20msg` | 12.000 | 12.000 | 100,00 | 0,00 | 0,002563 | 0,066573 | 3,67 / 5,00 | 29,24 |
| `CoAP_to_MQTT_10msg` | 6.000 | 652 | 10,87 | 89,13 | 0,002882 | 0,188417 | 0,31 / 1,00 | 29,32 |
| `CoAP_to_MQTT_20msg` | 12.000 | 746 | 6,22 | 93,78 | 0,002661 | 0,037372 | 0,30 / 1,00 | 29,44 |

**Catatan Singkat Hasil:**
* Arah **MQTT -> CoAP** mencapai keberhasilan 100% (0% loss) karena menggunakan mekanisme *event-driven* berbasis TCP.
* Arah **CoAP -> MQTT** mengalami *conversion loss* tinggi (89,13% dan 93,78%) yang konsisten dengan pola pada artikel acuan, disebabkan oleh laju pengiriman `POST` 10–20 pesan/detik yang menimpa buffer *single-slot* `/data` lebih cepat daripada interval polling `GET` 1 detik.

---

## Anggota Kelompok

| Nama | NIM | Peran |
| :--- | :--- | :--- |
| [Nama Anggota 1] | [NIM] | Arsitektur Docker, Broker MQTT, CoAP Server & Eksekusi Eksperimen |
| [Nama Anggota 2] | [NIM] | Implementasi Conversion Server Dua Arah, Deduplikasi & Logging `psutil` |
| [Nama Anggota 3] | [NIM] | Skrip Pengujian Otomatis, Pengolahan CSV/Grafik & Dokumentasi Laporan |
