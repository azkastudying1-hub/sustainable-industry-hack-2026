"""Tes logika keputusan. Jalankan: python tes.py"""
import unittest

from inti import komposisi, putuskan

A = {"minimal_item_sampel": 10, "batas_kontaminan": 5, "maks_polimer_lain_untuk_dicampur": 30,
     "batas_polimer_lain": {"HDPE": {"PP": 10, "PET": 2}}}


def k(h, p=0, t=0, x=0):
    return {"HDPE": h, "PP": p, "PET": t, "KONTAMINAN": x}


def p(komp, n=20, berat=50, stok=()):
    return putuskan("HDPE", komp, n, berat, list(stok), A)


class Tes(unittest.TestCase):
    def test_komposisi(self):
        self.assertEqual(komposisi([("HDPE", 3), ("PP", 1)]), k(75, 25))

    def test_dasar(self):
        self.assertEqual(p(k(100), n=9)["status"], "SAMPEL KURANG")
        self.assertEqual(p(k(90, 10))["status"], "TERIMA")
        self.assertEqual(p(k(94, 0, 0, 6))["status"], "SORTIR ULANG")
        self.assertEqual(p(k(60, 40))["status"], "SORTIR ULANG")
        self.assertEqual(p(k(80, 20))["status"], "TAHAN")

    def test_campur_kembali_ke_batas(self):
        d = {"id": "D", "sisa_kg": 200, "komposisi": k(98, 2)}
        h = p(k(80, 20), stok=[d])
        self.assertEqual((h["status"], h["donor"], h["donor_kg"]), ("CAMPUR", "D", 62.5))
        self.assertAlmostEqual((50 * 20 + 62.5 * 2) / 112.5, 10)  # hitung ulang kadar PP campuran

    def test_stok_kurang_atau_donor_kotor(self):
        self.assertEqual(p(k(80, 20), stok=[{"id": "D", "sisa_kg": 62, "komposisi": k(98, 2)}])["status"], "TAHAN")
        self.assertEqual(p(k(80, 20), stok=[{"id": "D", "sisa_kg": 999, "komposisi": k(90, 10)}])["status"], "TAHAN")

    def test_dua_polimer_pakai_yang_terberat(self):
        d = {"id": "D", "sisa_kg": 999, "komposisi": k(100)}
        self.assertEqual(p(k(80, 14, 6), stok=[d])["donor_kg"], 100)


if __name__ == "__main__":
    unittest.main()
