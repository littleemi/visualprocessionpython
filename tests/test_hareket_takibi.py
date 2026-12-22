import unittest

from src.komutlar.hareket_takibi import KaydirmaTakipci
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

    def test_yonetici_kaydirma_komutunu_calistirir(self) -> None:
        yurutucu = KomutYurutucu(kuru_calistirma=True)
        yonetici = KomutYoneticisi(yurutucu=yurutucu)

        baris = el_olustur(isaret=True, orta=True)
        self.assertIsNone(yonetici.isle(baris, simdi=1.0))
        self.assertTrue(yonetici.imlec_kilitli_mi)
        self.assertEqual(yonetici.isle(_eli_kaydir(baris, dy=-24), simdi=1.05), "kaydir_yukari")
        self.assertTrue(any(item.startswith("kaydir:") for item in yurutucu.gecmis))

    def test_kucuk_adim_yumusak_kaydirma_60fps(self) -> None:
        takipci = KaydirmaTakipci(hassasiyet=0.25, olu_bolge_px=0.8)
        baris = el_olustur(isaret=True, orta=True)

        self.assertEqual(takipci.guncelle(True, baris), 0)
        adimlar = [takipci.guncelle(True, _eli_kaydir(baris, dy=-2 * i)) for i in range(1, 21)]
        self.assertTrue(all(adim >= 0 for adim in adimlar))
        self.assertGreater(sum(adimlar), 0)

    def test_kayip_toleransi_kisa_kopmayi_tolere_eder(self) -> None:
        takipci = KaydirmaTakipci(hassasiyet=0.25, olu_bolge_px=0.8, kayip_toleransi=3)
        baris = el_olustur(isaret=True, orta=True)

        self.assertEqual(takipci.guncelle(True, baris), 0)
        # 2 karelik kopma tolerans içinde kalmalı (referans y korunmalı)
        self.assertEqual(takipci.guncelle(False, baris), 0)
        self.assertEqual(takipci.guncelle(False, baris), 0)
        self.assertGreater(takipci.guncelle(True, _eli_kaydir(baris, dy=-20)), 0)

        # Tolerans (3 kare) aşılınca (4. kopmada) referans sıfırlanmalı
        self.assertEqual(takipci.guncelle(False, baris), 0)
        self.assertEqual(takipci.guncelle(False, baris), 0)
        self.assertEqual(takipci.guncelle(False, baris), 0)
        self.assertEqual(takipci.guncelle(False, baris), 0)
        self.assertEqual(takipci.guncelle(True, _eli_kaydir(baris, dy=-50)), 0)


if __name__ == "__main__":
    unittest.main()
