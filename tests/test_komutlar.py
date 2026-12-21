import unittest
from unittest.mock import patch

from src.komutlar import (
    DurumKararlilikFiltresi,
    KomutYoneticisi,
    dinamik_durum_belirle,
    komutu_calistir,
    parmak_durumlari_bul,
)


def sahte_el_olustur(
    bas: bool = False,
    isaret: bool = False,
    orta: bool = False,
    yuzuk: bool = False,
    serce: bool = False,
) -> list[list[int]]:
    """İstenen parmakların açık/kapalı olduğu 21 noktalı sahte el koordinatları üretir."""
    noktalar = [[i, 200, 300] for i in range(21)]
    noktalar[0] = [0, 200, 300]  # Bilek
    noktalar[17] = [17, 240, 240]  # Serçe kökü

    # Baş parmak (3=eklem, 4=uç)
    noktalar[3] = [3, 170, 250]
    noktalar[4] = [4, 120, 220] if bas else [4, 210, 245]

    # Diğer 4 parmak: (kok, eklem, uc, x)
    parmaklar = [
        (5, 6, 8, 175, isaret),
        (9, 10, 12, 200, orta),
        (13, 14, 16, 225, yuzuk),
        (17, 18, 20, 250, serce),
    ]
    for kok, eklem, uc, x, acik in parmaklar:
        noktalar[kok] = [kok, x, 240]
        noktalar[eklem] = [eklem, x, 200]
        noktalar[uc] = [uc, x, 130] if acik else [uc, x, 245]

    return noktalar


class KomutTestleri(unittest.TestCase):
    def test_parmak_durumlari_temel_hareketler(self) -> None:
        self.assertEqual(parmak_durumlari_bul(sahte_el_olustur(isaret=True, orta=True)), "01100")
        self.assertEqual(parmak_durumlari_bul(sahte_el_olustur(isaret=True, serce=True)), "01001")
        self.assertEqual(parmak_durumlari_bul(sahte_el_olustur(bas=True, serce=True)), "10001")
        self.assertEqual(parmak_durumlari_bul(sahte_el_olustur()), "00000")

    def test_komut_yoneticisi_tutma_ve_bekleme(self) -> None:
        eslesmeler = {"01100": {"ad": "YouTube", "tur": "url", "hedef": "https://www.youtube.com"}}
        yonetici = KomutYoneticisi(eslesmeler, tutma_suresi_sn=1.0, bekleme_suresi_sn=3.0)

        # Başlangıç ve ara ilerleme
        d1 = yonetici.guncelle("01100", simdi=10.0)
        self.assertFalse(d1.tetiklendi)
        self.assertAlmostEqual(d1.ilerleme, 0.0)

        d2 = yonetici.guncelle("01100", simdi=10.5)
        self.assertFalse(d2.tetiklendi)
        self.assertAlmostEqual(d2.ilerleme, 0.5)

        # 1.0 sn dolunca tetiklenmeli
        d3 = yonetici.guncelle("01100", simdi=11.0)
        self.assertTrue(d3.tetiklendi)
        self.assertEqual(d3.komut_adi, "YouTube")

        # 3.0 sn bekleme süresinde tekrar tetiklenmemeli
        d4 = yonetici.guncelle("01100", simdi=12.5)
        self.assertFalse(d4.tetiklendi)
        self.assertTrue(d4.beklemede)

        # Bekleme sonrası tekrar hazır olmalı
        d5 = yonetici.guncelle("01100", simdi=14.1)
        self.assertFalse(d5.beklemede)
        self.assertEqual(d5.komut_adi, "YouTube")

    @patch("src.komutlar.webbrowser.open")
    @patch("src.komutlar.subprocess.Popen")
    def test_komutu_calistir_guvenlik_ve_turler(self, mock_popen, mock_open) -> None:
        self.assertTrue(komutu_calistir({"tur": "url", "hedef": "https://example.com"}))
        mock_open.assert_called_once_with("https://example.com")

        # Geçersiz URL şeması engellenmeli
        self.assertFalse(komutu_calistir({"tur": "url", "hedef": "javascript:alert(1)"}))

        self.assertTrue(komutu_calistir({"tur": "uygulama", "hedef": "calc.exe"}))
        mock_popen.assert_called_once_with(["calc.exe"], shell=False)

        self.assertFalse(komutu_calistir({"tur": "bilinmeyen", "hedef": "x"}))

    def test_yumruk_ile_mod_gecis_tetikleyici(self) -> None:
        tetikleyici = KomutYoneticisi(
            {"00000": {"ad": "Mod Degistir"}},
            tutma_suresi_sn=1.2,
            bekleme_suresi_sn=2.0,
        )
        yumruk_kodu = parmak_durumlari_bul(sahte_el_olustur())
        self.assertEqual(yumruk_kodu, "00000")

        self.assertFalse(tetikleyici.guncelle(yumruk_kodu, simdi=0.0).tetiklendi)
        self.assertFalse(tetikleyici.guncelle(yumruk_kodu, simdi=0.8).tetiklendi)
        self.assertTrue(tetikleyici.guncelle(yumruk_kodu, simdi=1.25).tetiklendi)
        # 2 sn bekleme boyunca tekrar geçiş olmamalı
        self.assertTrue(tetikleyici.guncelle(yumruk_kodu, simdi=2.0).beklemede)

    def test_dinamik_durum_belirle_modsuz_akis(self) -> None:
        eslesmeler = {
            "01100": {"ad": "YouTube", "tur": "url", "hedef": "https://www.youtube.com"},
            "01001": {"ad": "Hesap Makinesi", "tur": "uygulama", "hedef": "calc.exe"},
        }
        # Komut hareketi -> imleci durdurup komutu çalıştır
        self.assertEqual(dinamik_durum_belirle("01100", eslesmeler), "komut")
        self.assertEqual(dinamik_durum_belirle("01001", eslesmeler), "komut")
        # Açık avuç -> imleci durdur, 4 parmak -> kaydır
        self.assertEqual(dinamik_durum_belirle("11111", eslesmeler), "duraklat")
        self.assertEqual(dinamik_durum_belirle("01111", eslesmeler), "kaydirma")
        # Doğal işaret parmağı tutuşları (parmaklar yarı gevşek olsa bile) -> fare kesilmemeli
        self.assertEqual(dinamik_durum_belirle("01000", eslesmeler), "fare")
        self.assertEqual(dinamik_durum_belirle("11000", eslesmeler), "fare")
        self.assertEqual(dinamik_durum_belirle("00000", eslesmeler), "fare")

    def test_durum_kararlilik_filtresi_tek_kare_sapmayi_eler(self) -> None:
        filtre = DurumKararlilikFiltresi(onay_karesi=3, baslangic="fare")
        # 1-2 karelik anlık sapmada fare kesilmemeli
        self.assertEqual(filtre.guncelle("duraklat"), "fare")
        self.assertEqual(filtre.guncelle("duraklat"), "fare")
        self.assertEqual(filtre.guncelle("fare"), "fare")
        # 3 ardışık karede kararlı geçiş olmalı
        self.assertEqual(filtre.guncelle("kaydirma"), "fare")
        self.assertEqual(filtre.guncelle("kaydirma"), "fare")
        self.assertEqual(filtre.guncelle("kaydirma"), "kaydirma")


if __name__ == "__main__":
    unittest.main()
