# WastePass-AI: panduan kerja sampai submit

Alur: foto sampel karung → AI mengenali jenis plastik → manusia mengecek → keputusan (TERIMA, CAMPUR, TAHAN, SORTIR ULANG) → paspor QR.

**Belum ada model terlatih di sini.** AI baru bisa dipakai setelah kalian memotret sampel sendiri dan menjalankan `latih.py`.

## 1. Pasang (Python 3.10 ke atas)

Windows:
```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
Mac/Linux:
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Jadwal

| Waktu | Siapa | Kerjaan |
|---|---|---|
| 23 Des malam | Semua | Kumpulkan plastik bekas dari rumah/kos. Cuci, keringkan, kelompokkan menurut kode segitiga |
| 23 Des malam | Japir | Pasang aplikasi, pastikan `python tes.py` hasilnya OK |
| 24 Des pagi | Azka, Tio | Foto dataset (bagian 3). Pakai sarung tangan dan masker, foto juga prosesnya |
| 24 Des pagi | Farel | Wawancara 1–3 pengepul: cara cek jenis plastik, seberapa sering salah, kerugiannya |
| 24 Des siang | Japir | Latih model (bagian 4), periksa hasil potongan |
| 24 Des siang | Azzam | Baca Karaagac dkk. (2021) sebagai dasar batas PP 5% di HDPE, cari dasar untuk batas lain di `aturan.json` |
| 24 Des sore | Tio, Japir | Uji 10 batch (bagian 5), rekam video demo |
| 24 Des sore–malam | Farel, Azzam, Azka | Masukkan hasil ke proposal, lengkapi KTM dan surat pernyataan bermeterai |
| 24 Des malam | Ketua | Submit, simpan tangkapan layar bukti |

## 3. Foto dataset

| Kelas | Isi | Kode |
|---|---|---|
| HDPE | botol sampo, deterjen, jeriken | 2 |
| PP | gelas plastik, wadah makanan, tutup botol | 5 |
| PET | botol air minum | 1 |
| KONTAMINAN | sachet multilayer, kertas, kaleng, kayu | - |

- Barang tanpa kode yang jelas jangan dipakai.
- Target per kelas: **40 barang untuk `dataset/latih`** dan **15 barang LAIN untuk `dataset/uji`**.
- Barang yang sama tidak boleh ada di kedua folder, walaupun fotonya beda. Kalau dilanggar, akurasinya palsu.
- Alas polos **biru atau hijau** (karton/kain). Jangan putih, karena plastik bening dan putih akan hilang.
- Satu foto isi 6–10 barang sekelas, jarak minimal 3 cm, tidak menyentuh tepi foto. Potret tegak lurus dari atas.
- Ambil 2–3 foto per susunan, balik barangnya di antara foto.
- Cahaya, alas, dan jarak kamera harus sama untuk semua kelas. Kalau tiap kelas beda alas, AI malah menghafal alasnya.

## 4. Latih

```
python latih.py
```
Buka `hasil/potongan/` dan pastikan satu gambar berisi satu barang. Kalau pemotongan kacau, foto barang satu per satu lalu jalankan `python latih.py --utuh`. Dalam mode ini aplikasi juga menganggap satu foto = satu barang.

Bahan proposal: `hasil/confusion_matrix.png` dan `hasil/ringkasan.json`.

## 5. Uji batch

```
python app.py
```
Buka alamat yang muncul, bisa dari HP di wifi yang sama. Kalau HP tidak bisa membuka, izinkan Python di firewall.

1. Siapkan 10 batch berisi minimal 10 barang uji (bukan barang latih). Buat bervariasi: bersih, tercampur PP, dan terkontaminasi.
2. **Tulis isi sebenarnya di kertas sebelum difoto**, supaya pengecekan tidak ikut-ikutan tebakan AI.
3. Timbang, foto, lalu betulkan label sesuai catatan kertas.
4. Masukkan batch yang bersih lebih dulu, karena dipakai sebagai stok donor untuk keputusan CAMPUR.
5. Buka menu Hasil uji, unduh CSV untuk lampiran.

Jangan mengulang batch hanya karena hasilnya jelek. Tulis semuanya.

## 6. Yang boleh dan jangan ditulis di proposal

Boleh, kalau ujinya memang sudah dilakukan:
- Akurasi dan F1 dari `ringkasan.json`, lengkap dengan jumlah barang uji.
- "Bukti konsep skala laboratorium (TKT 3)".

Jangan:
- Akurasi di pabrik, penurunan reject, atau pengurangan CO2. Belum ada datanya.
- "Komposisi seluruh karung". Yang diukur adalah **sampel**, dihitung dari luas tampak, bukan berat.
- "Batas mutu industri". Hanya batas PP 5% di HDPE yang punya dasar jurnal (persen berat, limbah botol). Angka lain di `aturan.json` masih asumsi tim.
- "Blockchain" atau "tidak bisa dipalsukan". Sistem hanya bisa **mendeteksi** catatan yang berubah.

## Catatan teknis

- Pengenal: ciri MobileNetV3-Small pralatih (Google MediaPipe) + regresi logistik. Bukan YOLO.
- Kebutuhan donor: `kg = m × (x − L) / (L − d)`, dengan x kadar di batch, L batas, d kadar di donor. Belum menghitung compatibilizer atau suhu.
- Aplikasi tanpa login. Pakai hanya di wifi tepercaya.
- QR hanya terbuka selama aplikasi menyala dan HP di wifi yang sama.
- Pencampuran belum diuji fisik.
