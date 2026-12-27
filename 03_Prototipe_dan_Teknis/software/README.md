# WastePass-AI

**Sistem Pemeriksaan dan Penentu Pemakaian Batch Plastik Daur Ulang Berbasis Computer Vision dan Paspor Digital**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-lightgrey.svg)](https://flask.palletsprojects.com/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.10%2B-green.svg)](https://opencv.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](#lisensi)

**WastePass-AI** adalah perangkat lunak purwarupa pos pemeriksaan (*checkpoint*) di area timbang untuk pengolah plastik daur ulang skala kecil dan menengah (IKM). Aplikasi ini memotret sampel plastik dari tiap karung di atas nampan polos, mengenali jenis polimer (`HDPE`, `PP`, `PET`, dan `KONTAMINAN`) dengan *computer vision*, melibatkan pengecekan operator (*human-in-the-loop*), menghitung keputusan pemakaian batch—termasuk resep pencampuran antar-karung berbasis neraca massa—dan menerbitkan **paspor digital berkode QR** yang dilindungi rantai sidik digital **SHA-256**.

> **Status Kesiapan Teknologi:** Purwarupa TKT 3 (pembuktian konsep skala komputasi/laboratorium) yang dikembangkan untuk program *Sustainable Industry Hack 2026* — STP UPN "Veteran" Jawa Timur.

---

## Daftar Isi

- [Fitur Utama](#fitur-utama)
- [Teknologi yang Digunakan](#teknologi-yang-digunakan)
- [Prasyarat dan Instalasi](#prasyarat-dan-instalasi)
- [Susunan Project](#susunan-project)
- [Contoh Penggunaan](#contoh-penggunaan)
  - [1. Menjalankan Pengujian Unit](#1-menjalankan-pengujian-unit)
  - [2. Menyiapkan Dataset dan Melatih Model](#2-menyiapkan-dataset-dan-melatih-model)
  - [3. Menjalankan Aplikasi Web Pos Timbang](#3-menjalankan-aplikasi-web-pos-timbang)
  - [4. Konfigurasi Batas Mutu (`aturan.json`)](#4-konfigurasi-batas-mutu-aturanjson)
  - [5. Variabel Lingkungan (Opsional)](#5-variabel-lingkungan-opsional)
- [Batasan Purwarupa Saat Ini](#batasan-purwarupa-saat-ini)
- [Kontribusi](#kontribusi)
- [Lisensi](#lisensi)

---

## Fitur Utama

1. **Segmentasi Objek Otomatis di Atas Nampan**
   - Memisahkan beberapa potongan plastik sekaligus dari alas polos menggunakan pemodelan bidang warna di ruang warna CIE LAB, *Otsu thresholding*, operasi morfologi, dan penggabungan kontur berdekatan.
   - Mendukung mode `--utuh` (satu foto = satu objek) sebagai cadangan bila alas polos tidak tersedia.
2. **Pengenalan Jenis Plastik Ringan & Offline**
   - Menggunakan ekstraktor fitur **MobileNetV3-Small** (`.tflite`, ~4,1 MB) yang berjalan lokal di CPU laptop tanpa koneksi internet, dipadukan dengan klasifikasi *Logistic Regression* (`StandardScaler` + `class_weight="balanced"`).
   - Mengklasifikasikan 4 kelas: `HDPE`, `PP`, `PET`, dan `KONTAMINAN`.
3. **Verifikasi Operator (*Human-in-the-Loop*)**
   - Setiap hasil tebakan AI ditampilkan kembali kepada operator sebelum keputusan final diterbitkan.
   - Objek dengan tingkat keyakinan di bawah ambang (`batas_yakin_ai`, default `0.60`) otomatis ditandai dengan bingkai kuning agar menjadi prioritas pemeriksaan. Operator dapat memperbaiki label atau membuang deteksi palsu (`BUANG`).
4. **Mesin Keputusan Batch & Resep Pencampuran Neraca Massa**
   - Menentukan status pemakaian batch secara terukur:
     - **`TERIMA`**: Kadar polimer lain dan kontaminan memenuhi batas; batch otomatis masuk stok donor.
     - **`CAMPUR`**: Kadar polimer lain sedikit melewati batas, namun masih dapat diencerkan dengan batch donor berstatus `TERIMA` yang lebih murni menggunakan rumus neraca massa:
       ```text
       m2 = m1 * (x1 - L) / (L - x2)
       ```
       dengan `m1` = berat batch diperiksa (kg), `x1` = kadar pencampur batch (%), `L` = batas kadar (%), `x2` = kadar pencampur donor (%), dan `m2` = berat batch donor yang dibutuhkan (kg). Sisa stok donor otomatis berkurang di basis data.
     - **`TAHAN`**: Batch bisa diencerkan, tetapi belum ada stok donor yang mencukupi.
     - **`SORTIR ULANG`**: Kadar kontaminan melewati batas atau total polimer lain terlalu tinggi untuk diencerkan.
     - **`SAMPEL KURANG`**: Jumlah objek sampel kurang dari batas minimal (`minimal_item_sampel`).
5. **Paspor Digital Berkode QR & Rantai Integritas SHA-256**
   - Setiap batch yang selesai dicek mendapatkan halaman paspor digital berisi pemasok, waktu, berat, target polimer, komposisi sampel, keputusan, tautan batch donor (jika `CAMPUR`), serta kode QR siap cetak (*print-friendly*).
   - Setiap paspor diikat dengan hash **SHA-256 berantai** (*hash chain*) terhadap paspor sebelumnya sehingga setiap perubahan data pasca-terbit dapat langsung terdeteksi.
6. **Evaluasi & Ekspor Log Uji**
   - Skrip pelatihan menghasilkan metrik akurasi, F1 makro, `hasil/confusion_matrix.png`, `hasil/ringkasan.json`, dan pencegahan *data leakage* (pengecekan hash SHA-256 duplikat antara folder latih dan uji).
   - Halaman `/laporan` merangkum akurasi item, kesesuaian keputusan AI terhadap operator, rata-rata waktu proses, serta ekspor data ke CSV (`/log.csv`).

---

## Teknologi yang Digunakan

| Komponen | Teknologi / Pustaka | Peran |
|---|---|---|
| Bahasa Pemrograman | Python 3.10+ | Runtime utama backend, pelatihan model, dan pengujian |
| Web Framework | Flask (`>=3.0,<4`) | Server web pos timbang, routing halaman, dan antarmuka LAN |
| Computer Vision | OpenCV Headless (`>=4.10`) | Segmentasi objek, *preprocessing* gambar, dan inferensi TFLite via `cv2.dnn` |
| Deep Learning Backbone | MobileNetV3-Small (`.tflite`) | Ekstraktor fitur visual 1024-dimensi ringan untuk CPU lokal |
| Machine Learning | scikit-learn (`>=1.4,<1.14`) | `StandardScaler`, `LogisticRegression`, dan metrik evaluasi |
| Basis Data | SQLite 3 (`sqlite3` bawaan Python) | Penyimpanan batch, item sampel, stok donor, dan rantai SHA-256 |
| Pembuat QR Code | `qrcode[pil]` (`>=7.4`) | Pembuatan kode QR PNG untuk tautan paspor digital |
| Visualisasi Evaluasi | Matplotlib (`>=3.8`) | Pembuatan grafik *confusion matrix* saat pelatihan |
| Antarmuka | HTML5, CSS3, Jinja2 | Antarmuka responsif untuk laptop & ponsel di jaringan lokal |

---

## Prasyarat dan Instalasi

### Prasyarat

- **Python 3.10 atau lebih baru** (teruji pada Python 3.12).
- `pip` dan `venv` untuk manajemen lingkungan virtual.
- Jaringan Wi-Fi/LAN lokal (opsional, jika ingin membuka aplikasi dan memindai QR dari ponsel).

### Langkah Instalasi

1. **Kloning repositori**
   ```bash
   git clone <url-repositori-anda>
   cd wastepass-ai
   ```

2. **Buat dan aktifkan virtual environment**

   **Windows (PowerShell / CMD):**
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Pasang dependensi**
   ```bash
   pip install -r requirements.txt
   ```

---

## Susunan Project

```text
wastepass-ai/
├── app.py                          # Aplikasi web Flask (pos timbang, cek AI, paspor QR, laporan & CSV)
├── inti.py                         # Modul inti: segmentasi objek, ekstraksi fitur TFLite, klasifikasi, neraca massa
├── latih.py                        # Pipeline pelatihan & evaluasi model (menghasilkan pengenal.npz & metrik)
├── tes.py                          # Unit test untuk perhitungan komposisi dan logika keputusan batch
├── aturan.json                     # Konfigurasi ambang batas mutu, keyakinan AI, dan minimal sampel
├── requirements.txt                # Daftar dependensi Python
├── PANDUAN.md                      # Panduan operasional pengumpulan data dan uji lapangan tim
├── .gitignore                      # Mengabaikan data.db, hasil/, model/pengenal.npz, .venv/, __pycache__/
├── model/
│   └── mobilenet_v3_small.tflite   # Backbone MobileNetV3-Small pralatih (~4,1 MB)
├── templates/
│   ├── dasar.html                  # Layout induk & styling responsif (termasuk mode cetak label)
│   ├── beranda.html                # Daftar batch di pos timbang & alamat akses LAN
│   ├── baru.html                   # Formulir input pemasok, berat, target polimer, dan unggah foto sampel
│   ├── cek.html                    # Antarmuka pengecekan & koreksi tebakan AI oleh operator
│   ├── paspor.html                 # Halaman paspor digital batch, QR code, dan status integritas SHA-256
│   └── laporan.html                # Ringkasan hasil uji batch dan tautan unduh log CSV
└── dataset/
    ├── latih/                      # Foto latih per kelas (HDPE, PP, PET, KONTAMINAN)
    └── uji/                        # Foto uji terpisah per kelas (HDPE, PP, PET, KONTAMINAN)
```

> **Catatan:** Berkas `model/pengenal.npz`, `data.db`, dan folder `hasil/` akan dibuat otomatis saat Anda menjalankan `latih.py` dan `app.py`.

---

## Contoh Penggunaan

### 1. Menjalankan Pengujian Unit

Verifikasi logika perhitungan komposisi dan neraca massa pencampuran sebelum menggunakan aplikasi:

```bash
python tes.py
```

Keluaran yang diharapkan:

```text
.....
----------------------------------------------------------------------
Ran 5 tests in 0.002s

OK
```

### 2. Menyiapkan Dataset dan Melatih Model

Repositori ini menyertakan *backbone* `model/mobilenet_v3_small.tflite`, tetapi **belum menyertakan bobot klasifikasi terlatih (`model/pengenal.npz`)**.

1. Masukkan foto plastik ke folder `dataset/latih/<KELAS>/` dan foto barang yang berbeda ke `dataset/uji/<KELAS>/` untuk keempat kelas: `HDPE`, `PP`, `PET`, dan `KONTAMINAN`.
   - Gunakan alas polos kontras (misalnya biru atau hijau) dan beri jarak antar-objek minimal 3 cm agar segmentasi akurat.
   - Jangan meletakkan foto atau barang yang sama di folder `latih` dan `uji` (`latih.py` akan otomatis menolak jika menemukan file identik).
2. Jalankan pelatihan:
   ```bash
   python latih.py
   ```
   Atau gunakan mode tanpa segmentasi otomatis (jika satu foto berisi tepat satu objek):
   ```bash
   python latih.py --utuh
   ```
3. Periksa keluaran pelatihan di folder `hasil/`:
   - `hasil/potongan/` — verifikasi hasil pemotongan objek.
   - `hasil/confusion_matrix.png` — matriks kebingungan pada data uji.
   - `hasil/ringkasan.json` — akurasi, F1 makro, metrik per kelas, dan kecepatan inferensi (ms/objek).
   - `model/pengenal.npz` — model terlatih yang siap dipakai oleh `app.py`.

### 3. Menjalankan Aplikasi Web Pos Timbang

```bash
python app.py
```

Terminal akan menampilkan alamat lokal dan alamat LAN:

```text
Buka di laptop: http://127.0.0.1:5000
Buka di HP (wifi sama): http://192.168.x.x:5000
```

**Alur pemakaian di aplikasi:**
1. Buka menu **Batch baru** (`/baru`), masukkan nama pemasok, berat karung (kg), polimer target (`HDPE`, `PP`, atau `PET`), dan unggah satu atau beberapa foto sampel di nampan.
2. Pada halaman **Cek tebakan AI** (`/batch/<id>/cek`), periksa setiap potongan gambar—terutama yang berbingkai kuning—lalu klik **Simpan dan terbitkan paspor**.
3. Halaman **Paspor batch** (`/paspor/<id>`) akan menampilkan keputusan (`TERIMA`, `CAMPUR`, `TAHAN`, `SORTIR ULANG`, atau `SAMPEL KURANG`), resep pencampuran beserta tautan batch donor jika relevan, kode QR, dan verifikasi rantai SHA-256. Klik **Cetak label** untuk mencetak paspor.
4. Buka menu **Hasil uji** (`/laporan`) untuk memantau akurasi operasional dan mengunduh log melalui **Unduh CSV** (`/log.csv`).

### 4. Konfigurasi Batas Mutu (`aturan.json`)

Batas mutu dapat disesuaikan dengan standar fasilitas tanpa mengubah kode sumber:

```json
{
  "catatan": "HDPE-PP 5: Karaagac, Koch & Archodoulaki (2021), rPE-HD botol, dalam persen BERAT. Batas lain ASUMSI TIM. Aplikasi mengukur persen luas tampak, jadi hubungan luas-berat masih harus diuji.",
  "minimal_item_sampel": 10,
  "batas_yakin_ai": 0.60,
  "batas_kontaminan": 5,
  "batas_polimer_lain": {
    "HDPE": {"PP": 5, "PET": 2},
    "PP":   {"HDPE": 10, "PET": 2},
    "PET":  {"HDPE": 2, "PP": 2}
  },
  "maks_polimer_lain_untuk_dicampur": 30
}
```

### 5. Variabel Lingkungan (Opsional)

| Variabel | Default | Keterangan |
|---|---|---|
| `PORT` | `5000` | Port server Flask |
| `WASTEPASS_DB` | `./data.db` | Lokasi berkas basis data SQLite |
| `WASTEPASS_URL` | IP LAN otomatis | URL dasar yang disematkan pada kode QR paspor |

---

## Batasan Purwarupa Saat Ini

- **Persen luas vs. persen berat:** Komposisi dihitung dari luas piksel tampak objek pada sampel (atau rasio jumlah objek pada mode `--utuh`), bukan berat seluruh karung. Kalibrasi hubungan luas terhadap berat dijadwalkan pada tahap TKT 4.
- **Input timbangan manual:** Berat karung masih dimasukkan secara manual (integrasi timbangan digital sel beban HX711 + ESP32 direncanakan pada tahap fabrikasi purwarupa).
- **Cakupan kelas polimer:** Saat ini mendukung `HDPE`, `PP`, `PET`, dan `KONTAMINAN` (penambahan kelas `LDPE` masuk dalam peta jalan pengembangan).
- **Keamanan jaringan:** Aplikasi belum dilengkapi sistem autentikasi/login dan dirancang untuk dijalankan pada jaringan LAN/Wi-Fi lokal yang tepercaya.

---

## Kontribusi

Kontribusi sangat terbuka untuk pengembangan lebih lanjut, termasuk peningkatan akurasi model pada limbah plastik lokal, kalibrasi luas-ke-berat, penambahan kelas polimer (`LDPE`), dan integrasi perangkat keras timbangan/kamera.

1. *Fork* repositori ini.
2. Buat *branch* fitur baru (`git checkout -b fitur/nama-fitur`).
3. Lakukan perubahan dan pastikan pengujian tetap lulus (`python tes.py`).
4. *Commit* perubahan Anda dengan pesan yang jelas (`git commit -m "Tambah fitur ..."`).
5. *Push* ke *branch* Anda (`git push origin fitur/nama-fitur`).
6. Ajukan *Pull Request* dengan penjelasan ringkas mengenai perubahan dan hasil pengujiannya.

---

## Lisensi

Proyek ini dilisensikan di bawah **Lisensi MIT**.

```text
MIT License

Copyright (c) 2026 Tim WastePass-AI

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
