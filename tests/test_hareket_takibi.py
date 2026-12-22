import unittest

from src.komutlar.hareket_takibi import KaydirmaTakipci, SavurmaTakipci
from src.komutlar.komut_yoneticisi import KomutYoneticisi
from src.komutlar.komut_yurutucu import KomutYurutucu
from tests.test_jest_tanima import el_olustur


def _eli_kaydir(noktalar: list[list[int]], dx: int = 0, dy: int = 0) -> list[list[int]]:
    return [[idx, x + dx, y + dy] for idx, x, y in noktalar]


class HareketTakibiTestleri(unittest.TestCase):
    def test_kaydirma_olu_bolge_ve_yon(self) -> None:
        takipci = KaydirmaTakipci(hassasiyet=0.25, olu_bolge_px=4.0)
        baris = el_olustur(isaret=True, orta=True)

        # İlk kare referans alır
        self.assertEqual(takipci.guncelle(True, baris), 0)
        # Ölü bölge içindeki titreşim yok sayılmalı
        self.assertEqual(takipci.guncelle(True, _eli_kaydir(baris, dy=-2)), 0)
        # Yukarı hareket (dy < 0) pozitif scroll üretmeli
        self.assertGreater(takipci.guncelle(True, _eli_kaydir(baris, dy=-22)), 0)
        # Aşağı hareket (dy > 0) negatif scroll üretmeli
        self.assertLess(takipci.guncelle(True, _eli_kaydir(baris, dy=2)), 0)

        # Poz bırakılınca sıfırlanmalı
        self.assertEqual(takipci.guncelle(False, baris), 0)
        self.assertEqual(takipci.guncelle(True, _eli_kaydir(baris, dy=-50)), 0)

    def test_savurma_sag_sol_ve_bekleme(self) -> None:
        takipci = SavurmaTakipci(esik_orani=0.8, pencere_sn=0.35, bekleme_sn=0.8)
        uc = el_olustur(isaret=True, orta=True, yuzuk=True)  # el boyutu = 100

        self.assertIsNone(takipci.guncelle(True, uc, simdi=1.0))
        self.assertIsNone(takipci.guncelle(True, _eli_kaydir(uc, dx=40), simdi=1.1))
        self.assertEqual(takipci.guncelle(True, _eli_kaydir(uc, dx=90), simdi=1.2), "savurma_sag")

        # Bekleme süresi içinde geri dönüş hareketi tekrar tetiklememeli
        self.assertIsNone(takipci.guncelle(True, _eli_kaydir(uc, dx=0), simdi=1.4))

        # Bekleme geçince sola savurma algılanmalı
        self.assertIsNone(takipci.guncelle(True, _eli_kaydir(uc, dx=90), simdi=2.1))
        self.assertEqual(takipci.guncelle(True, _eli_kaydir(uc, dx=0), simdi=2.25), "savurma_sol")

    def test_yonetici_kaydirma_ve_savurma_komutlarini_calistirir(self) -> None:
        yurutucu = KomutYurutucu(kuru_calistirma=True)
        yonetici = KomutYoneticisi(yurutucu=yurutucu)

        baris = el_olustur(isaret=True, orta=True)
        self.assertIsNone(yonetici.isle(baris, simdi=1.0))
        self.assertTrue(yonetici.imlec_kilitli_mi)
        self.assertEqual(yonetici.isle(_eli_kaydir(baris, dy=-24), simdi=1.05), "kaydir_yukari")

        uc = el_olustur(isaret=True, orta=True, yuzuk=True)
        self.assertIsNone(yonetici.isle(uc, simdi=2.0))
        self.assertTrue(yonetici.imlec_kilitli_mi)
        self.assertEqual(yonetici.isle(_eli_kaydir(uc, dx=95), simdi=2.15), "sonraki_sekme")
        self.assertIn("sonraki_sekme", yurutucu.gecmis)


if __name__ == "__main__":
    unittest.main()
