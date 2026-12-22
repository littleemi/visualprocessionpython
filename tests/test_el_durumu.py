import sys
import types
import unittest
from unittest.mock import patch

from src.el_durumu import (
    DurumKararlilikFiltresi,
    dinamik_durum_belirle,
    parmak_durumlari_bul,
)
from src.kamera import _sistem_komut_yoneticisi_olustur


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


class ElDurumuTestleri(unittest.TestCase):
    def test_parmak_durumlari_gezinme_pozlari(self) -> None:
        self.assertEqual(parmak_durumlari_bul(sahte_el_olustur(isaret=True)), "01000")
        self.assertEqual(
            parmak_durumlari_bul(sahte_el_olustur(isaret=True, orta=True, yuzuk=True, serce=True)),
            "01111",
        )
        self.assertEqual(
            parmak_durumlari_bul(
                sahte_el_olustur(bas=True, isaret=True, orta=True, yuzuk=True, serce=True)
            ),
            "11111",
        )
        self.assertEqual(parmak_durumlari_bul(sahte_el_olustur()), "00000")

    def test_dinamik_durum_belirle_saf_gezinme_akisi(self) -> None:
        # Açık avuç -> imleci durdur, 4 parmak -> sayfa kaydır
        self.assertEqual(dinamik_durum_belirle("11111"), "duraklat")
        self.assertEqual(dinamik_durum_belirle("01111"), "kaydirma")

        # İşaret parmağı, yumruk (00000) ve diğer el pozları fare akışını asla kesmemeli
        for kod in ("01000", "11000", "00000", "01100", "01001", "10001"):
            self.assertEqual(dinamik_durum_belirle(kod), "fare")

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
        # Fare moduna dönüş anlık olmalı (gecikme yapmamalı)
        self.assertEqual(filtre.guncelle("fare"), "fare")

    def test_sistem_komut_paketi_yoksa_guvenli_doner(self) -> None:
        with patch.dict(sys.modules, {"src.komutlar.komut_yoneticisi": None}):
            yonetici, aktif = _sistem_komut_yoneticisi_olustur()
        self.assertIsNone(yonetici)
        self.assertFalse(aktif)

    def test_sistem_komut_paketi_varsa_kapali_baslar(self) -> None:
        class SahteKomutYoneticisi:
            def __init__(self, ayarlar: dict) -> None:
                self.ayarlar = ayarlar

        sahte_modul = types.ModuleType("src.komutlar.komut_yoneticisi")
        sahte_modul.KomutYoneticisi = SahteKomutYoneticisi  # type: ignore[attr-defined]
        sahte_modul.komut_ayari_yukle = lambda: {"genel": {"aktif": True}}  # type: ignore[attr-defined]

        with patch.dict(sys.modules, {"src.komutlar.komut_yoneticisi": sahte_modul}):
            yonetici, aktif = _sistem_komut_yoneticisi_olustur()

        self.assertIsInstance(yonetici, SahteKomutYoneticisi)
        # Lazer fare ergonomisini korumak için başlangıçta kapalı ('c' ile açılır)
        self.assertFalse(aktif)


if __name__ == "__main__":
    unittest.main()
