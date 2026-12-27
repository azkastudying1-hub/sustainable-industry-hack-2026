"""Inti WastePass-AI: potong objek dari foto nampan, kenali jenisnya, tentukan keputusan batch."""
import json
from pathlib import Path

import cv2
import numpy as np

AKAR = Path(__file__).resolve().parent
KELAS = ["HDPE", "PP", "PET", "KONTAMINAN"]
FILE_MODEL = AKAR / "model" / "pengenal.npz"
EKSTENSI = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
_jaringan = None


def aturan():
    return json.loads((AKAR / "aturan.json").read_text(encoding="utf-8"))


def baca_gambar(data: bytes, sisi_maks=1600):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if img is None:
        raise ValueError("Foto tidak terbaca. Pakai JPG/PNG (di iPhone: Kamera > Format > Paling Kompatibel).")
    skala = sisi_maks / max(img.shape[:2])
    return cv2.resize(img, None, fx=skala, fy=skala, interpolation=cv2.INTER_AREA) if skala < 1 else img


def _gabung_dekat(kotak, celah):
    """Satukan potongan yang berdekatan, misalnya tutup dan badan botol bening."""
    grup = [[x, y, x + w, y + h, luas] for x, y, w, h, luas in kotak]
    berubah = True
    while berubah:
        berubah = False
        for i in range(len(grup)):
            for j in range(i + 1, len(grup)):
                a, b = grup[i], grup[j]
                if (a[0] - celah < b[2] and b[0] - celah < a[2] and a[1] - celah < b[3] and b[1] - celah < a[3]):
                    grup[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), a[4] + b[4]]
                    del grup[j]
                    berubah = True
                    break
            if berubah:
                break
    return [(x1, y1, x2 - x1, y2 - y1, luas) for x1, y1, x2, y2, luas in grup]


def potong_objek(img, luas_min=0.004, utuh=False):
    """Pisahkan objek dari alas polos. Hasil: daftar dict {gambar, luas(px), kotak}.

    utuh=True: seluruh foto dianggap satu barang (cadangan bila alas polos tidak tersedia).
    """
    if utuh:
        t, l = img.shape[:2]
        return [{"gambar": img, "luas": 1.0, "kotak": (0, 0, l, t)}]
    t, l = img.shape[:2]
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    b = max(4, min(t, l) // 50)
    # Warna alas dimodelkan sebagai bidang miring supaya cahaya yang tidak rata tidak dianggap objek.
    yy, xx = np.mgrid[0:t, 0:l].astype(np.float32)
    M = np.stack([np.ones_like(xx), xx / l, yy / t], axis=-1)
    di_tepi = np.zeros((t, l), bool)
    di_tepi[:b] = di_tepi[-b:] = True
    di_tepi[:, :b] = di_tepi[:, -b:] = True
    A, W = M[di_tepi], lab[di_tepi]
    pakai = np.linalg.norm(W - np.median(W, axis=0), axis=1) < 40
    if pakai.sum() < 100:
        pakai[:] = True
    koef, *_ = np.linalg.lstsq(A[pakai], W[pakai], rcond=None)
    beda = lab - M @ koef
    beda[..., 0] *= 0.45  # bayangan terutama mengubah kecerahan, bukan warna
    jarak = np.clip(np.linalg.norm(beda, axis=2), 0, 255).astype(np.uint8)
    ambang, _ = cv2.threshold(jarak, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    topeng = (jarak > max(12, min(ambang, 40))).astype(np.uint8) * 255
    k = max(3, min(t, l) // 120) | 1
    inti = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    topeng = cv2.morphologyEx(topeng, cv2.MORPH_OPEN, inti)
    topeng = cv2.morphologyEx(topeng, cv2.MORPH_CLOSE, inti, iterations=2)
    kontur, _ = cv2.findContours(topeng, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    warna_alas = np.median(np.concatenate([x.reshape(-1, 3) for x in (img[:b], img[-b:])]), axis=0)
    kotak = [(*cv2.boundingRect(c), cv2.contourArea(c)) for c in kontur
             if cv2.contourArea(c) >= 0.15 * luas_min * t * l]
    hasil = []
    for x, y, w, h, luas in _gabung_dekat(kotak, 0.012 * max(t, l)):
        if luas < luas_min * t * l:
            continue
        sisi = int(max(w, h) * 1.1)
        kanvas = np.full((sisi, sisi, 3), warna_alas, np.uint8)
        ox, oy = (sisi - w) // 2, (sisi - h) // 2
        kanvas[oy:oy + h, ox:ox + w] = img[y:y + h, x:x + w]
        hasil.append({"gambar": kanvas, "luas": float(luas), "kotak": (x, y, w, h)})
    hasil.sort(key=lambda o: (o["kotak"][1] // max(1, t // 5), o["kotak"][0]))
    return hasil


def ciri(img):
    """Ciri visual dari MobileNetV3-Small pralatih."""
    global _jaringan
    if _jaringan is None:
        # Dibaca lewat Python supaya aman untuk path Windows yang mengandung huruf khusus.
        isi = np.frombuffer((AKAR / "model" / "mobilenet_v3_small.tflite").read_bytes(), np.uint8)
        _jaringan = cv2.dnn.readNetFromTFLite(isi)
    _jaringan.setInput(cv2.dnn.blobFromImage(img, 1 / 127.5, (224, 224), (127.5,) * 3, swapRB=True))
    v = _jaringan.forward().reshape(-1).astype(np.float64)
    return v / (np.linalg.norm(v) + 1e-9)


class Pengenal:
    def __init__(self, file=FILE_MODEL):
        if not Path(file).exists():
            raise FileNotFoundError("Model belum dilatih. Isi folder dataset lalu jalankan: python latih.py")
        d = np.load(file, allow_pickle=False)
        self.kelas, self.w, self.b, self.rata, self.skala = (
            [str(k) for k in d["kelas"]], d["w"], d["b"], d["rata"], d["skala"])
        self.utuh = bool(d["utuh"])  # cara memotong harus sama dengan saat dilatih

    def peluang(self, img):
        z = self.w @ ((ciri(img) - self.rata) / self.skala) + self.b
        z = np.exp(z - z.max())
        return z / z.sum()

    def kenali(self, img):
        p = self.peluang(img)
        i = int(p.argmax())
        return self.kelas[i], float(p[i])


def komposisi(item):
    """item: daftar (label, luas). Hasil: persen luas per kelas."""
    total = sum(l for _, l in item) or 1
    return {k: round(100 * sum(l for j, l in item if j == k) / total, 2) for k in KELAS}


def putuskan(target, komp, n, berat_kg, stok, atr=None):
    """Tentukan nasib batch.

    stok: batch berstatus TERIMA dengan target sama: {id, sisa_kg, komposisi}.
    CAMPUR memakai neraca massa: kg donor = m * (x - L) / (L - d) untuk tiap polimer
    lain yang melewati batas L; x = kadar di batch ini, d = kadar di donor.
    """
    a = atr or aturan()
    if n < a["minimal_item_sampel"]:
        return {"status": "SAMPEL KURANG", "alasan": f"Baru {n} item, minimal {a['minimal_item_sampel']}."}
    if komp["KONTAMINAN"] > a["batas_kontaminan"]:
        return {"status": "SORTIR ULANG",
                "alasan": f"Kontaminan {komp['KONTAMINAN']:.1f}% melewati batas {a['batas_kontaminan']}%."}
    batas = a["batas_polimer_lain"][target]
    lebih = {p: komp[p] for p, L in batas.items() if komp[p] > L}
    if not lebih:
        return {"status": "TERIMA", "alasan": f"Semua kadar polimer selain {target} di bawah batas."}
    rinci = ", ".join(f"{p} {x:.1f}% (batas {batas[p]}%)" for p, x in lebih.items())
    total_lain = sum(komp[p] for p in batas)
    if total_lain > a["maks_polimer_lain_untuk_dicampur"]:
        return {"status": "SORTIR ULANG",
                "alasan": f"{rinci}. Total polimer lain {total_lain:.1f}%, terlalu tinggi untuk diencerkan."}
    calon = []
    for s in stok:
        if any(s["komposisi"][p] >= batas[p] for p in lebih):
            continue
        perlu = max(berat_kg * (x - batas[p]) / (batas[p] - s["komposisi"][p]) for p, x in lebih.items())
        if perlu <= s["sisa_kg"]:
            calon.append((perlu, s["id"]))
    if not calon:
        return {"status": "TAHAN", "alasan": f"{rinci}. Bisa diencerkan, tetapi belum ada stok donor yang cukup."}
    perlu, donor = min(calon)
    perlu = float(np.ceil(perlu * 100) / 100)
    return {"status": "CAMPUR", "donor": donor, "donor_kg": perlu,
            "alasan": f"{rinci}. Campur dengan {perlu:.2f} kg dari batch {donor} agar kembali ke batas."}
