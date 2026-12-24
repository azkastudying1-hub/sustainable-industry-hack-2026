# WastePass-AI

**Sistem Pemeriksaan dan Penentu Pemakaian Batch Plastik Daur Ulang Berbasis Computer Vision dan Paspor Digital**

> Lampiran Bukti Kesiapan Teknologi (**TKT 3**) — *Sustainable Industry Hack 2026*, STP UPN "Veteran" Jawa Timur  
> Sub-Fokus Tema: **Smart Waste Factory** (AI, sensor, dan kendali proses pengolahan limbah)  
> Mitra Industri Sasaran: **PT Siklus Karya Global (Robries)**, Surabaya

---

## Ringkasan Proyek

Fasilitas daur ulang plastik skala kecil dan menengah sering menerima karung bahan baku berisi campuran jenis plastik (misalnya botol HDPE bercampur tutup PP) tanpa angka kadar yang terukur. Padahal, pada HDPE daur ulang dari limbah botol, kadar polipropilena (PP) yang masih dapat diterima dilaporkan hingga **5% berat** (*Karaagac, Koch, & Archodoulaki, 2021*).

**WastePass-AI** menyediakan *pipeline* pembuktian konsep (TKT 3) hulu ke hilir yang:
1. Mengklasifikasikan sampel foto plastik ke dalam 4 kelas (`HDPE`, `PP`, `PET`, `Kontaminan`).
2. Menerapkan *Human-in-the-Loop* (penandaan prediksi berkeyakinan rendah untuk diverifikasi operator).
3. Menghitung resep pencampuran antar-batch berbasis persamaan neraca massa dan menetapkan 1 dari 4 status batch.
4. Menerbitkan **Paspor Digital** berkode QR yang diikat rantai hash **SHA-256** anti-manipulasi.

---

## Fitur Utama

- **Akuisisi & Pemisahan Data Anti-Kebocoran (*Anti-Data Leakage*):** Menggabungkan dataset publik **EcoSortAI** (`HDPE`, `PP`, `PET`) dan **TrashNet** (`metal`, `paper`, `cardboard` sebagai `Kontaminan`), lalu mengelompokkan foto mirip menggunakan *perceptual hash* (`pHash`) dan `StratifiedGroupKFold` (5 fold, `SEED = 42`).
- **Prapemrosesan Pemisahan Alas Nampan:** Menggunakan *thresholding* Otsu adaptif (OpenCV) dengan deteksi polaritas latar otomatis dan *guardrail* luas kontur (`76,1%` foto berhasil dipotong objeknya).
- **Model Ringan *Offline-Ready* (`MobileNetV3-Small`):** Dilatih dengan *transfer learning*, *class-weighted loss* (penalti tambahan `1,15×` untuk kelas `PP`), dan *early stopping* berbasis Macro-F1. Bobot diekspor dalam format FP32 (**5,93 MB**) dan FP16 (**3,00 MB**).
- **Mesin Keputusan & Kalkulator Neraca Massa:** Menerapkan rumus pencampuran:
  $$m_2 = m_1 \times \frac{x_1 - L}{L - x_2}$$
  untuk menentukan status batch secara deterministik: `DITERIMA`, `DICAMPUR`, `DITAHAN`, atau `DISORTIR ULANG`.
- **Simulasi 60 Batch & Evaluasi *Human-in-the-Loop*:** Membandingkan kinerja **AI Murni** vs **AI + Koreksi Operator** (ambang *confidence* `< 0,75`) pada 6 skenario (10 batch × 20 barang per skenario).
- **Paspor Digital QR & Rantai SHA-256:** Menghasilkan kartu paspor digital beresolusi 300 DPI dengan QR Code tersemat dan fungsi `verify_chain()` yang telah diuji *tamper check* (deteksi otomatis bila data batch lama diubah).

---

## Ringkasan Hasil Uji TKT 3

Pengujian dijalankan pada Google Colab (**Tesla T4**, `SEED = 42`) menggunakan data publik:

| Metrik | Hasil |
| :--- | :---: |
| Jumlah Data Fold 0 (Latih / Uji) | `2.221` / `547` foto |
| Akurasi 4 Kelas (Fold 0) | **93,05%** |
| Macro-F1 (Fold 0) | **92,78%** |
| Akurasi 3 Jenis Plastik (`HDPE`, `PP`, `PET`) | **92,19%** |
| Salah Tebak Kritis `PP -> HDPE` | `3` dari `116` foto PP |
| Stabilitas Akurasi 5-Fold Group CV | **93,48% ± 1,38%** |
| Ukuran Bobot Model (FP32 / FP16) | `5,93 MB` / **3,00 MB** |
| Waktu Inferensi 20 Foto (Tesla T4) | **9,29 ms** |
| Simulasi 60 Batch — AI Murni | `31 / 60` sesuai |
| Simulasi 60 Batch — AI + Operator (`conf < 0,75`) | `35 / 60` sesuai |
| *False Accept* (dari 40 batch bermasalah) | **0 / 40** (keduanya) |
| Rata-rata Item Ditandai untuk Cek Operator | `0,98 / 20` barang |

### Hasil Per Kelas (`tabel_6_evaluasi_model.csv`)

| Kelas | Precision (%) | Recall (%) | F1-Score (%) | Support |
| :--- | :---: | :---: | :---: | :---: |
| HDPE | 95,5 | 93,2 | 94,3 | 161 |
| PP | 88,9 | 89,7 | 89,3 | 116 |
| PET | 91,1 | 93,3 | 92,2 | 120 |
| Kontaminan | 95,3 | 95,3 | 95,3 | 150 |
| **Akurasi Keseluruhan (4 Kelas)** | **93,05** | **93,05** | **93,05** | **547** |
| **Macro-F1 Rata-rata** | **92,78** | **92,78** | **92,78** | **547** |

### Visualisasi Bukti Lampiran

**Gambar L1 — Paspor Digital Batch & QR Code (SHA-256 Berantai)**

![Paspor Digital Batch QR](gambar_L1_paspor_batch_qr.png)

**Gambar L2 — Matriks Kebingungan (547 Foto Uji)**

![Confusion Matrix](gambar_L2_confusion_matrix.png)

> **Catatan Keterbatasan TKT 3:** Pengujian menggunakan foto dataset publik (EcoSortAI commit `84e7030f` dan TrashNet commit `6fa2b878`) dengan kelas kontaminan berasal dari sumber berbeda. Persentase pada simulasi 60 batch dihitung dari jumlah sampel barang (bukan berat), dan koreksi operator disimulasikan selalu benar. Validasi fisik lokal dan uji FTIR direncanakan pada tahap TKT 4–6.

---

## Teknologi yang Digunakan

- **Bahasa & Runtime:** Python 3.10+, Google Colab (Tesla T4 GPU)
- **Deep Learning:** PyTorch, TorchVision (`MobileNetV3-Small`)
- **Computer Vision & Hashing:** OpenCV (`opencv-python-headless`), Pillow, `imagehash` (`pHash`)
- **Evaluasi & Data:** NumPy, Pandas, Scikit-learn (`StratifiedGroupKFold`, `classification_report`)
- **Visualisasi & Paspor Digital:** Matplotlib (300 DPI), `qrcode[pil]`, `hashlib` (SHA-256)

---

## Prasyarat Instalasi

### Opsi 1 — Google Colab (Direkomendasikan)
Tidak perlu instalasi lokal. Cukup unggah file notebook `wastepass_ai_tkt3_colab (2).ipynb` ke Google Colab, aktifkan runtime **T4 GPU**, lalu jalankan **`Runtime -> Run all`**. Paket tambahan ringan (`imagehash`, `qrcode[pil]`, `opencv-python-headless`) terpasang otomatis di Bagian 1 tanpa menimpa PyTorch bawaan Colab.

### Opsi 2 — Lingkungan Lokal
Pastikan **Python 3.10+** dan **Git** telah terpasang, lalu instal pustaka yang dibutuhkan:

```bash
pip install torch torchvision scikit-learn imagehash opencv-python-headless "qrcode[pil]" Pillow pandas numpy matplotlib
```

---

## Susunan Project

```text
.
├── README.md                              # Dokumentasi utama repositori
├── LICENSE                                # Lisensi MIT
├── .gitignore                             # Pengecualian file sementara
├── wastepass_ai_tkt3_colab (2).ipynb      # Notebook Colab utama yang telah dijalankan
├── mobilenetv3_small_wastepass_fp16.pth   # Bobot model terkompresi FP16 (3,00 MB)
├── mobilenetv3_small_wastepass_fp32.pth   # Bobot model penuh FP32 (5,93 MB)
├── gambar_L1_paspor_batch_qr.png          # Visual Paspor Digital + QR Code (Lampiran 1)
├── gambar_L2_confusion_matrix.png         # Matriks Kebingungan 4 kelas (Lampiran 1)
├── gambar_preprocessing_nampan.png        # Visual before-after pemisahan alas nampan
├── gambar_kurva_pelatihan.png             # Kurva Loss, Akurasi, & Macro-F1 (Fold 0)
├── gambar_benchmark_5fold.png             # Grafik stabilitas akurasi 5-Fold Group CV
├── gambar_simulasi_60_batch.png           # Perbandingan AI Murni vs AI + Operator
├── tabel_6_evaluasi_model.csv             # Metrik evaluasi per kelas (Bab 3.1)
├── tabel_7_simulasi_60_batch.csv          # Log keputusan 60 batch (20 barang/batch)
├── log_paspor_sha256_berantai.json        # Bukti rantai hash SHA-256 3 batch contoh
└── ringkasan_metrik_proposal.json         # Ringkasan angka tunggal untuk proposal
```

---

## Contoh Penggunaan

### 1. Memuat Bobot Model `MobileNetV3-Small` (FP16)

```python
import torch
import torch.nn as nn
from torchvision import models

CLASSES = ["HDPE", "PP", "PET", "Kontaminan"]

model = models.mobilenet_v3_small(weights=None)
model.classifier[3] = nn.Linear(model.classifier[3].in_features, len(CLASSES))
state_dict = torch.load("mobilenetv3_small_wastepass_fp16.pth", map_location="cpu")
model.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in state_dict.items()})
model.eval()
```

### 2. Menghitung Kebutuhan Pencampuran (Neraca Massa)

```python
def hitung_pencampuran(m1: float, x1: float, L: float, x2: float) -> float:
    if x1 <= L:
        raise ValueError("x1 sudah memenuhi atau di bawah batas L.")
    if x2 >= L:
        raise ValueError("x2 batch donor harus lebih kecil dari batas L.")
    return round(m1 * (x1 - L) / (L - x2), 2)

# Contoh 1 (Bab 2.1 proposal): 20 kg HDPE (PP 12%) + donor (PP 1%) -> batas 5%
print(hitung_pencampuran(20.0, 12.0, 5.0, 1.0))  # Output: 35.0 kg

# Contoh 2 (Gambar L1): 20 kg HDPE (PP 15%) + donor (PP 0%) -> batas 5%
print(hitung_pencampuran(20.0, 15.0, 5.0, 0.0))  # Output: 40.0 kg
```

### 3. Memverifikasi Keutuhan Rantai SHA-256

```python
import hashlib, json

def compute_hash(entry: dict) -> str:
    payload = {k: v for k, v in entry.items() if k != "current_hash"}
    payload_str = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((payload_str + entry["prev_hash"]).encode("utf-8")).hexdigest()

with open("log_paspor_sha256_berantai.json", encoding="utf-8") as f:
    ledger = json.load(f)

prev = "0" * 64
for entry in ledger:
    assert entry["prev_hash"] == prev, f"Tautan terputus: {entry['batch_id']}"
    assert entry["current_hash"] == compute_hash(entry), f"Data berubah: {entry['batch_id']}"
    prev = entry["current_hash"]

print(f"Rantai utuh: {len(ledger)} batch terverifikasi.")
```

---

## Kontribusi

Kontribusi sangat terbuka untuk pengembangan menuju tahap TKT 4–6 (penambahan data plastik lokal, kelas LDPE, dan validasi fisik). Langkah berkontribusi:

1. **Fork** repositori ini.
2. Buat *branch* fitur baru (`git checkout -b fitur/nama-fitur`).
3. Lakukan *commit* perubahan dengan pesan yang jelas (`git commit -m "Tambah fitur ..."`).
4. **Push** ke *branch* Anda (`git push origin fitur/nama-fitur`).
5. Ajukan **Pull Request** dengan penjelasan singkat mengenai perubahan dan hasil pengujiannya.

---

## Lisensi

Proyek ini dilisensikan di bawah **MIT License** — lihat file [LICENSE](LICENSE) untuk detail lengkap.

---

## Referensi Dataset & Pustaka

- Yadav, S. (2025). *EcoSortAI*. GitHub. https://github.com/sauravyadav1008/EcoSortAI
- Thung, G., & Yang, M. (2016). *TrashNet*. GitHub. https://github.com/garythung/trashnet
- Karaagac, E., Koch, T., & Archodoulaki, V.-M. (2021). The effect of PP contamination in recycled HDPE from post-consumer bottle waste. *Waste Management*, 119, 285–294.
- Howard, A., dkk. (2019). Searching for MobileNetV3. *Proceedings of the IEEE/CVF ICCV*, 1314–1324.
