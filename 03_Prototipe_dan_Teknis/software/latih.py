"""Latih dan uji pengenal plastik.

dataset/latih/<KELAS>/*.jpg : foto untuk belajar
dataset/uji/<KELAS>/*.jpg   : foto BARANG YANG BERBEDA, hanya untuk menguji
Satu foto boleh berisi banyak barang asalkan satu kelas dan tidak saling menempel.
"""
import argparse
import hashlib
import json
import shutil
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.preprocessing import StandardScaler

import inti

warnings.filterwarnings("ignore", category=FutureWarning, module="sklearn")


def muat(folder: Path, hasil: Path, putar: bool, utuh: bool):
    X, y, n_objek, sidik = [], [], {}, set()
    for kelas in inti.KELAS:
        foto = sorted(p for p in (folder / kelas).glob("*") if p.suffix.lower() in inti.EKSTENSI)
        tujuan = hasil / "potongan" / folder.name / kelas
        tujuan.mkdir(parents=True, exist_ok=True)
        n_objek[kelas] = 0
        for f in foto:
            data = f.read_bytes()
            sidik.add(hashlib.sha256(data).hexdigest())
            try:
                objek = inti.potong_objek(inti.baca_gambar(data), utuh=utuh)
            except ValueError as e:
                print(f"  LEWATI {f}: {e}")
                continue
            if not objek:
                print(f"  PERINGATAN {f}: tidak ada objek ditemukan, cek alas dan cahaya")
            for i, o in enumerate(objek):
                g = o["gambar"]
                ok, buf = cv2.imencode(".jpg", g)
                (tujuan / f"{f.stem}_{i}.jpg").write_bytes(buf.tobytes())
                for v in ([g, cv2.flip(g, 1), cv2.rotate(g, cv2.ROTATE_90_CLOCKWISE), cv2.rotate(g, cv2.ROTATE_180)]
                          if putar else [g]):
                    X.append(inti.ciri(v)); y.append(kelas)
                n_objek[kelas] += 1
        print(f"  {folder.name}/{kelas}: {len(foto)} foto, {n_objek[kelas]} objek")
    return np.array(X), np.array(y), n_objek, sidik


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", type=Path, default=inti.AKAR / "dataset")
    ap.add_argument("--hasil", type=Path, default=inti.AKAR / "hasil")
    ap.add_argument("--model", type=Path, default=inti.FILE_MODEL)
    ap.add_argument("--utuh", action="store_true", help="satu foto = satu barang, tanpa pemotongan otomatis")
    a = ap.parse_args()
    if (a.hasil / "potongan").exists():
        shutil.rmtree(a.hasil / "potongan")
    print("Membaca foto...")
    Xl, yl, nl, sl = muat(a.dataset / "latih", a.hasil, True, a.utuh)
    Xu, yu, nu, su = muat(a.dataset / "uji", a.hasil, False, a.utuh)
    kosong = [f"{b}/{k}" for b, n in (("latih", nl), ("uji", nu)) for k in inti.KELAS if n[k] == 0]
    if kosong:
        sys.exit("BERHENTI: belum ada objek di " + ", ".join(kosong))
    if sl & su:
        sys.exit("BERHENTI: ada foto yang sama di folder latih dan uji. Hasil uji jadi tidak sah.")

    sk = StandardScaler().fit(Xl)
    m = LogisticRegression(C=0.01, max_iter=3000, class_weight="balanced").fit(sk.transform(Xl), yl)
    a.model.parent.mkdir(parents=True, exist_ok=True)
    np.savez(a.model, kelas=np.array([str(k) for k in m.classes_]), w=m.coef_, b=m.intercept_,
             rata=sk.mean_, skala=sk.scale_, utuh=a.utuh)

    P = m.predict(sk.transform(Xu))
    cm = confusion_matrix(yu, P, labels=inti.KELAS)
    r = classification_report(yu, P, labels=inti.KELAS, output_dict=True, zero_division=0)
    akurasi = float((P == yu).mean())
    contoh = np.zeros((224, 224, 3), np.uint8)
    t = time.perf_counter()
    for _ in range(20):
        inti.ciri(contoh)
    ms = (time.perf_counter() - t) / 20 * 1000

    fig, ax = plt.subplots(figsize=(5.2, 4.4), dpi=200)
    ax.imshow(cm, cmap="Greens")
    ax.set_xticks(range(len(inti.KELAS)), inti.KELAS); ax.set_yticks(range(len(inti.KELAS)), inti.KELAS)
    ax.set_xlabel("Tebakan AI"); ax.set_ylabel("Jenis sebenarnya")
    for i in range(len(cm)):
        for j in range(len(cm)):
            ax.text(j, i, cm[i, j], ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black")
    ax.set_title(f"Matriks kebingungan (n uji = {len(yu)})", fontsize=10)
    fig.tight_layout(); fig.savefig(a.hasil / "confusion_matrix.png")

    ringkas = {"waktu": datetime.now().isoformat(timespec="seconds"), "objek_latih": nl, "objek_uji": nu,
               "akurasi_uji": round(akurasi, 4), "f1_makro": round(r["macro avg"]["f1-score"], 4),
               "per_kelas": {k: {x: round(v, 4) for x, v in r[k].items()} for k in inti.KELAS},
               "ms_per_objek_di_laptop_ini": round(ms, 1)}
    (a.hasil / "ringkasan.json").write_text(json.dumps(ringkas, indent=2), encoding="utf-8")
    print(f"\nAkurasi uji {akurasi:.1%} | F1 makro {r['macro avg']['f1-score']:.1%} | {ms:.0f} ms/objek")
    for k in inti.KELAS:
        print(f"  {k:<11} presisi {r[k]['precision']:.1%}  recall {r[k]['recall']:.1%}  n={int(r[k]['support'])}")
    if min(nu.values()) < 15:
        print("CATATAN: ada kelas dengan kurang dari 15 objek uji. Tulis jumlah n ini di proposal.")
    print(f"Hasil tersimpan di {a.hasil}. Periksa folder potongan/ untuk memastikan objek terpotong benar.")


if __name__ == "__main__":
    main()
