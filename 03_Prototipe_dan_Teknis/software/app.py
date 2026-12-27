"""Aplikasi pos timbang WastePass-AI. Jalankan: python app.py"""
import base64
import csv
import hashlib
import io
import json
import os
import secrets
import socket
import sqlite3
import time
from datetime import datetime

import cv2
import qrcode
from flask import Flask, Response, abort, g, redirect, render_template, request, url_for

import inti

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024
app.config["DB"] = os.environ.get("WASTEPASS_DB", str(inti.AKAR / "data.db"))
PORT = int(os.environ.get("PORT", 5000))
_model = None


def model():
    global _model
    if _model is None:
        _model = inti.Pengenal()
    return _model


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DB"])
        g.db.row_factory = sqlite3.Row
        g.db.executescript("""
        CREATE TABLE IF NOT EXISTS batch(id TEXT PRIMARY KEY, urut INTEGER UNIQUE, waktu TEXT, pemasok TEXT,
          berat REAL, target TEXT, detik_ai REAL, status TEXT, isi TEXT, sebelum TEXT, sidik TEXT, sisa REAL);
        CREATE TABLE IF NOT EXISTS item(id INTEGER PRIMARY KEY, batch TEXT, gambar TEXT, luas REAL,
          ai TEXT, yakin REAL, asli TEXT);""")
    return g.db


@app.teardown_appcontext
def tutup(_):
    if "db" in g:
        g.pop("db").close()


def alamat():
    if os.environ.get("WASTEPASS_URL"):
        return os.environ["WASTEPASS_URL"].rstrip("/")
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # tidak mengirim paket, hanya mencari IP wifi laptop
        ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        s.close()
    return f"http://{ip}:{PORT}"


def ambil(bid):
    b = db().execute("SELECT * FROM batch WHERE id=?", (bid,)).fetchone()
    return b or abort(404)


def hitung_sidik(isi, sebelum):
    return hashlib.sha256((sebelum + isi).encode()).hexdigest()


def rantai_utuh():
    """True bila isi semua paspor masih cocok dengan sidiknya dan urutannya tersambung."""
    sebelum = ""
    for b in db().execute("SELECT isi,sebelum,sidik FROM batch WHERE sidik IS NOT NULL ORDER BY urut"):
        if b["sebelum"] != sebelum or hitung_sidik(b["isi"], b["sebelum"]) != b["sidik"]:
            return False
        sebelum = b["sidik"]
    return True


@app.get("/")
def beranda():
    baris = db().execute("SELECT * FROM batch ORDER BY waktu DESC").fetchall()
    return render_template("beranda.html", baris=baris, alamat=alamat(), ada_model=inti.FILE_MODEL.exists())


@app.route("/baru", methods=["GET", "POST"])
def baru():
    if request.method == "GET":
        return render_template("baru.html", target=list(inti.aturan()["batas_polimer_lain"]), galat=None, f={})
    f = request.form
    try:
        berat = float(f.get("berat", "").replace(",", "."))
        if not 0 < berat < 100000:
            raise ValueError("Berat harus lebih dari 0 kg.")
        if f.get("target") not in inti.aturan()["batas_polimer_lain"]:
            raise ValueError("Pilih polimer target.")
        if not f.get("pemasok", "").strip():
            raise ValueError("Isi nama pemasok.")
        m = model()
        mulai, item = time.perf_counter(), []
        for foto in request.files.getlist("foto"):
            for o in inti.potong_objek(inti.baca_gambar(foto.read()), utuh=m.utuh):
                label, yakin = m.kenali(o["gambar"])
                kecil = cv2.resize(o["gambar"], (200, 200), interpolation=cv2.INTER_AREA)
                item.append((base64.b64encode(cv2.imencode(".jpg", kecil)[1]).decode(), o["luas"], label, yakin))
        detik = time.perf_counter() - mulai
        if not item:
            raise ValueError("Tidak ada objek terdeteksi. Pakai alas polos yang warnanya beda dari sampel.")
    except (ValueError, FileNotFoundError) as e:
        pesan = str(e) if "could not convert" not in str(e) else "Berat harus berupa angka."
        return render_template("baru.html", target=list(inti.aturan()["batas_polimer_lain"]), galat=pesan, f=f), 400
    bid = secrets.token_hex(4).upper()
    d = db()
    d.execute("INSERT INTO batch(id,waktu,pemasok,berat,target,detik_ai,status) VALUES(?,?,?,?,?,?,?)",
              (bid, datetime.now().isoformat(timespec="seconds"), f["pemasok"].strip()[:80], berat, f["target"],
               detik, "MENUNGGU CEK"))
    d.executemany("INSERT INTO item(batch,gambar,luas,ai,yakin) VALUES(?,?,?,?,?)", [(bid, *i) for i in item])
    d.commit()
    return redirect(url_for("cek", bid=bid))


@app.route("/batch/<bid>/cek", methods=["GET", "POST"])
def cek(bid):
    b = ambil(bid)
    if b["sidik"]:
        return redirect(url_for("paspor", bid=bid))
    d = db()
    item = d.execute("SELECT * FROM item WHERE batch=? ORDER BY id", (bid,)).fetchall()
    if request.method == "GET":
        return render_template("cek.html", b=b, item=item, kelas=inti.KELAS, batas=inti.aturan()["batas_yakin_ai"])
    asli = {i["id"]: request.form.get(f"i{i['id']}") for i in item}
    if any(v not in inti.KELAS + ["BUANG"] for v in asli.values()):
        abort(400)
    d.execute("BEGIN IMMEDIATE")
    if ambil(bid)["sidik"]:  # form terkirim dua kali
        d.rollback()
        return redirect(url_for("paspor", bid=bid))
    pakai = [i for i in item if asli[i["id"]] != "BUANG"]
    stok = [{"id": s["id"], "sisa_kg": s["sisa"], "komposisi": json.loads(s["isi"])["komposisi"]}
            for s in d.execute("SELECT * FROM batch WHERE status='TERIMA' AND target=? AND sisa>0", (b["target"],))]
    atr = inti.aturan()

    def nilai(label):
        k = inti.komposisi([(label(i), i["luas"]) for i in pakai])
        return k, inti.putuskan(b["target"], k, len(pakai), b["berat"], stok, atr)
    komp, kep = nilai(lambda i: asli[i["id"]])
    komp_ai, kep_ai = nilai(lambda i: i["ai"])
    isi = json.dumps({"id": bid, "waktu": b["waktu"], "pemasok": b["pemasok"], "berat_kg": b["berat"],
                      "target": b["target"], "jumlah_item": len(pakai), "komposisi": komp, "keputusan": kep,
                      "tebakan_ai": {"komposisi": komp_ai, "status": kep_ai["status"]}, "aturan": atr},
                     ensure_ascii=False, sort_keys=True)
    akhir = d.execute("SELECT urut,sidik FROM batch WHERE sidik IS NOT NULL ORDER BY urut DESC LIMIT 1").fetchone()
    sebelum, urut = (akhir["sidik"], akhir["urut"] + 1) if akhir else ("", 1)
    d.executemany("UPDATE item SET asli=? WHERE id=?", [(v, k) for k, v in asli.items()])
    d.execute("UPDATE batch SET urut=?,status=?,isi=?,sebelum=?,sidik=?,sisa=? WHERE id=?",
              (urut, kep["status"], isi, sebelum, hitung_sidik(isi, sebelum),
               b["berat"] if kep["status"] == "TERIMA" else 0, bid))
    if kep["status"] == "CAMPUR":
        d.execute("UPDATE batch SET sisa=sisa-? WHERE id=?", (kep["donor_kg"], kep["donor"]))
    d.commit()
    return redirect(url_for("paspor", bid=bid))


@app.get("/paspor/<bid>")
def paspor(bid):
    b = ambil(bid)
    if not b["sidik"]:
        return redirect(url_for("cek", bid=bid))
    url = f"{alamat()}/paspor/{bid}"
    buf = io.BytesIO()
    qrcode.make(url, box_size=8, border=2).save(buf, format="PNG")
    return render_template("paspor.html", b=b, p=json.loads(b["isi"]), url=url, utuh=rantai_utuh(),
                           qr=base64.b64encode(buf.getvalue()).decode())


def data_uji():
    hasil = []
    for b in db().execute("SELECT * FROM batch WHERE sidik IS NOT NULL ORDER BY urut"):
        it = db().execute("SELECT ai,asli FROM item WHERE batch=? AND asli!='BUANG'", (b["id"],)).fetchall()
        p = json.loads(b["isi"])
        hasil.append({"id": b["id"], "waktu": b["waktu"], "pemasok": b["pemasok"], "berat_kg": b["berat"],
                      "target": b["target"], "item": len(it), "item_benar": sum(i["ai"] == i["asli"] for i in it),
                      "keputusan_ai": p["tebakan_ai"]["status"], "keputusan_akhir": b["status"],
                      "detik_ai": round(b["detik_ai"], 2),
                      **{f"persen_{k}": p["komposisi"][k] for k in inti.KELAS}})
    return hasil


@app.get("/laporan")
def laporan():
    h = data_uji()
    n = sum(x["item"] for x in h)
    r = {"batch": len(h), "item": n,
         "akurasi": 100 * sum(x["item_benar"] for x in h) / n if n else None,
         "cocok": sum(x["keputusan_ai"] == x["keputusan_akhir"] for x in h),
         "detik": sum(x["detik_ai"] for x in h) / len(h) if h else None}
    return render_template("laporan.html", h=h, r=r)


@app.get("/log.csv")
def log_csv():
    h, buf = data_uji(), io.StringIO()
    if h:
        w = csv.DictWriter(buf, h[0].keys())
        w.writeheader()
        for x in h:
            if x["pemasok"][:1] in "=+-@":
                x["pemasok"] = "'" + x["pemasok"]
            w.writerow(x)
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=log_uji_batch.csv"})


if __name__ == "__main__":
    print(f"\nBuka di laptop: http://127.0.0.1:{PORT}\nBuka di HP (wifi sama): {alamat()}\n")
    app.run(host="0.0.0.0", port=PORT)
