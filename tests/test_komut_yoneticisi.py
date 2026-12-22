import json
import tempfile
import unittest
from pathlib import Path

from src.fare_kontrol import SistemFaresi
from src.komutlar.durum_makinesi import JestDurumMakinesi
from src.komutlar.komut_yoneticisi import KomutYoneticisi, komut_ayari_yukle
from src.komutlar.komut_yurutucu import KomutYurutucu, kisayol_coz
from tests.test_jest_tanima import el_olustur


class DurumMakinesiTestleri(unittest.TestCase):
    def test_tek_seferlik_jest_onay_ve_birakma_kilidi(self) -> None:
        makine = JestDurumMakinesi(onay_karesi=3, bekleme_sn=0.5)

        self.assertIsNone(makine.guncelle("yumruk", simdi=1.0))
        self.assertIsNone(makine.guncelle("yumruk", simdi=1.03))
        self.assertEqual(makine.guncelle("yumruk", simdi=1.06), "yumruk")

        # El yumrukta kalmaya devam ederse tekrar tetiklenmemeli
        self.assertIsNone(makine.guncelle("yumruk", simdi=2.0))

        # El bırakılıp tekrar yapıldığında (ve bekleme geçince) yeniden tetiklenmeli
        self.assertIsNone(makine.guncelle(None, simdi=2.1))
        self.assertIsNone(makine.guncelle("yumruk", simdi=2.2))
        self.assertIsNone(makine.guncelle("yumruk", simdi=2.23))
        self.assertEqual(makine.guncelle("yumruk", simdi=2.26), "yumruk")

    def test_tekrarli_jest_basili_tuttukca_tekrarlar(self) -> None:
        makine = JestDurumMakinesi(
            onay_karesi=2,
            bekleme_sn=1.0,
            tekrar_bekleme_sn=0.3,
            tekrarli_jestler=["basparmak_yukari"],
        )

        self.assertIsNone(makine.guncelle("basparmak_yukari", simdi=1.0))
        self.assertEqual(makine.guncelle("basparmak_yukari", simdi=1.05), "basparmak_yukari")
        # Bekleme süresi dolmadan tekrar etmemeli
        self.assertIsNone(makine.guncelle("basparmak_yukari", simdi=1.2))
        # 0.3 sn geçince eli bırakmadan tekrar tetiklenmeli
        self.assertEqual(makine.guncelle("basparmak_yukari", simdi=1.4), "basparmak_yukari")

    def test_kayip_toleransi_tek_kare_kopmayi_tolere_eder(self) -> None:
        makine = JestDurumMakinesi(onay_karesi=3, bekleme_sn=0.5, kayip_toleransi=1)

        # Onay ortasında 1 karelik None sayacı sıfırlamamalı
        self.assertIsNone(makine.guncelle("yumruk", simdi=1.0))
        self.assertIsNone(makine.guncelle(None, simdi=1.03))
        self.assertIsNone(makine.guncelle("yumruk", simdi=1.06))
        self.assertEqual(makine.guncelle("yumruk", simdi=1.09), "yumruk")

        # Kilitli tek seferlik jestte 1 karelik kopma çift tetikleme yapmamalı
        self.assertIsNone(makine.guncelle(None, simdi=1.2))
        self.assertIsNone(makine.guncelle("yumruk", simdi=2.0))

        # Tolerans aşılınca (2 ardışık None) kilit sıfırlanıp yeniden tetiklenebilmeli
        self.assertIsNone(makine.guncelle(None, simdi=2.05))
        self.assertIsNone(makine.guncelle(None, simdi=2.08))
        self.assertIsNone(makine.guncelle("yumruk", simdi=2.11))
        self.assertIsNone(makine.guncelle("yumruk", simdi=2.14))
        self.assertEqual(makine.guncelle("yumruk", simdi=2.17), "yumruk")


class KomutYoneticisiTestleri(unittest.TestCase):
    def test_ayar_yukle_ozel_dosya_ve_varsayilan(self) -> None:
        varsayilan = komut_ayari_yukle(Path("olmayan_komutlar.json"))
        self.assertIn("yumruk", varsayilan["eslemeler"])

        with tempfile.TemporaryDirectory() as tmpdir:
            yol = Path(tmpdir) / "komutlar.json"
            yol.write_text(
                json.dumps({"genel": {"onay_karesi": 2}, "eslemeler": {"yumruk": "ses_kapat"}}),
                encoding="utf-8",
            )
            yuklenen = komut_ayari_yukle(yol)
            self.assertEqual(yuklenen["genel"]["onay_karesi"], 2)
            self.assertEqual(yuklenen["eslemeler"], {"yumruk": "ses_kapat"})

    def test_yurutucu_kuru_calistirma_ve_bilinmeyen_komut(self) -> None:
        yurutucu = KomutYurutucu(kuru_calistirma=True)
        self.assertTrue(yurutucu.calistir("sag_tik"))
        self.assertTrue(yurutucu.calistir("kisayol:mod+c"))
        self.assertFalse(yurutucu.calistir("olmayan_komut"))
        self.assertFalse(yurutucu.calistir("kisayol:"))
        self.assertEqual(yurutucu.gecmis, ["sag_tik", "kisayol:mod+c"])

    def test_kisayol_coz_platform_donusumu(self) -> None:
        self.assertEqual(kisayol_coz("kisayol:mod+c", platform="darwin"), ["command", "c"])
        self.assertEqual(kisayol_coz("kisayol:mod+c", platform="win32"), ["ctrl", "c"])
        self.assertEqual(kisayol_coz("kisayol:space", platform="darwin"), ["space"])
        self.assertIsNone(kisayol_coz("sag_tik"))
        self.assertIsNone(kisayol_coz("kisayol:mod+"))

    def test_yonetici_el_pozundan_komut_tetikler(self) -> None:
        ayarlar = {
            "genel": {
                "aktif": True,
                "onay_karesi": 2,
                "varsayilan_bekleme_sn": 0.5,
                "tekrar_bekleme_sn": 0.2,
            },
            "tekrarli_jestler": ["basparmak_yukari"],
            "eslemeler": {"yumruk": "medya_oynat_duraklat", "basparmak_yukari": "ses_ac"},
        }
        yurutucu = KomutYurutucu(kuru_calistirma=True)
        yonetici = KomutYoneticisi(ayarlar=ayarlar, yurutucu=yurutucu)

        acik_el = el_olustur(bas="acik", isaret=True, orta=True, yuzuk=True, serce=True)
        yumruk = el_olustur()

        # Açık el nötr olmalı, komut tetiklememeli ve imleci kilitlememeli
        self.assertIsNone(yonetici.isle(acik_el, simdi=1.0))
        self.assertFalse(yonetici.imlec_kilitli_mi)

        # Yumruk 2 karede medya_oynat_duraklat çalıştırmalı
        self.assertIsNone(yonetici.isle(yumruk, simdi=1.1))
        self.assertTrue(yonetici.imlec_kilitli_mi)
        self.assertEqual(yonetici.isle(yumruk, simdi=1.15), "medya_oynat_duraklat")
        self.assertEqual(yurutucu.gecmis, ["medya_oynat_duraklat"])

    def test_yurutucu_gui_failsafe_kapali_ve_sistem_faresi(self) -> None:
        yurutucu = KomutYurutucu(kuru_calistirma=True)
        gui = yurutucu._gui()
        self.assertFalse(gui.FAILSAFE)

        fare = SistemFaresi(failsafe=False)
        genislik, yukseklik = fare.ekran_boyutu()
        konum_x, konum_y = fare.imlec_konumu()
        self.assertGreater(genislik, 0)
        self.assertGreater(yukseklik, 0)
        self.assertIsInstance(konum_x, float)
        self.assertIsInstance(konum_y, float)


if __name__ == "__main__":
    unittest.main()
