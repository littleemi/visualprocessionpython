import json
import tempfile
import unittest
from pathlib import Path

from src.fare_kontrol import (
    VARSAYILAN_AYARLAR,
    TiklamaDurumMakinesi,
    ayar_yukle,
    goreli_imlec_guncelle,
    imlec_yumusat,
    kistirma_orani_hesapla,
    koordinat_esle,
)


def sahte_el_koordinatlari(
    bas_parmak: tuple[int, int],
    isaret_parmak: tuple[int, int],
    bilek: tuple[int, int] = (200, 300),
    orta_kok: tuple[int, int] = (200, 200),
) -> list[list[int]]:
    """Testler için 21 eklem noktalı sahte el koordinat listesi üretir."""
    noktalar = [[i, 0, 0] for i in range(21)]
    noktalar[0] = [0, bilek[0], bilek[1]]
    noktalar[4] = [4, bas_parmak[0], bas_parmak[1]]
    noktalar[8] = [8, isaret_parmak[0], isaret_parmak[1]]
    noktalar[9] = [9, orta_kok[0], orta_kok[1]]
    return noktalar


class FareKontrolTestleri(unittest.TestCase):
    def test_koordinat_esle_aktif_cerceve_sinirlari(self) -> None:
        self.assertEqual(
            koordinat_esle(120, 80, 640, 360, 1920, 1080, cerceve_payi_x=120, cerceve_payi_y=80),
            (0.0, 0.0),
        )
        self.assertEqual(
            koordinat_esle(520, 280, 640, 360, 1920, 1080, cerceve_payi_x=120, cerceve_payi_y=80),
            (1919.0, 1079.0),
        )
        # Çerçeve dışındaki değerler kenara kırpılmalı
        self.assertEqual(
            koordinat_esle(10, 350, 640, 360, 1920, 1080, cerceve_payi_x=120, cerceve_payi_y=80),
            (0.0, 1079.0),
        )

    def test_imlec_yumusat_olu_bolge_ve_uyarlanabilir_hiz(self) -> None:
        self.assertEqual(imlec_yumusat(500, 300, None, None), (500.0, 300.0))

        # Ölü bölge içindeki küçük titreşimde imleç sabit kalmalı
        self.assertEqual(
            imlec_yumusat(101.5, 201.0, 100.0, 200.0, olu_bolge_px=3.0),
            (100.0, 200.0),
        )

        # Büyük harekette max_alpha kullanılmalı
        x, y = imlec_yumusat(
            200.0,
            200.0,
            100.0,
            200.0,
            min_alpha=0.15,
            max_alpha=0.65,
            hiz_esigi_px=80.0,
            olu_bolge_px=3.0,
        )
        self.assertAlmostEqual(x, 165.0)
        self.assertAlmostEqual(y, 200.0)

    def test_imlec_yumusat_gecersiz_alpha(self) -> None:
        with self.assertRaises(ValueError):
            imlec_yumusat(100, 100, 50, 50, min_alpha=0.0, max_alpha=0.5)
        with self.assertRaises(ValueError):
            imlec_yumusat(100, 100, 50, 50, min_alpha=0.7, max_alpha=0.5)

    def test_kistirma_orani_ve_histerezis_tiklama(self) -> None:
        yakin = sahte_el_koordinatlari((200, 150), (225, 150))  # 25 / 100 = 0.25
        mesafe, oran = kistirma_orani_hesapla(yakin)
        self.assertAlmostEqual(mesafe, 25.0)
        self.assertAlmostEqual(oran, 0.25)

        makine = TiklamaDurumMakinesi(basla_orani=0.33, birak_orani=0.44, onay_karesi=2)
        self.assertFalse(makine.guncelle(0.50))  # Açık
        self.assertFalse(makine.guncelle(0.25))  # Tek kare gürültü -> henüz tıklama
        self.assertFalse(makine.guncelle(0.50))  # Geri açıldı -> sayaç sıfırlanır
        self.assertFalse(makine.guncelle(0.25))  # 1. onay karesi
        self.assertTrue(makine.guncelle(0.25))  # 2. onay karesi -> TIK!
        self.assertFalse(makine.guncelle(0.28))  # Hâlâ basılı -> tekrar tıklama
        self.assertFalse(makine.guncelle(0.40))  # Ara bölge (histerezis) -> henüz bırakmadı
        self.assertFalse(makine.guncelle(0.50))  # Parmak açıldı -> sıfırlandı
        self.assertFalse(makine.guncelle(0.30))  # 1. onay karesi
        self.assertTrue(makine.guncelle(0.30))  # 2. onay karesi -> ikinci TIK!

    def test_ayar_yukle_eksik_ve_ozel_dosya(self) -> None:
        varsayilan = ayar_yukle(Path("olmayan_dosya.json"))
        self.assertEqual(varsayilan, VARSAYILAN_AYARLAR)

        with tempfile.TemporaryDirectory() as tmpdir:
            ozel_yol = Path(tmpdir) / "ayarlar.json"
            ozel_yol.write_text(
                json.dumps({"fare_kontrol": {"min_yumusatma": 0.2}}),
                encoding="utf-8",
            )
            yuklenen = ayar_yukle(ozel_yol)
            self.assertEqual(yuklenen["fare_kontrol"]["min_yumusatma"], 0.2)
            self.assertEqual(yuklenen["kamera"]["genislik"], 640)

    def test_goreli_imlec_guncelle_touchpad_modu(self) -> None:
        # İlk karede mevcut konum korunmalı
        self.assertEqual(
            goreli_imlec_guncelle(300, 200, None, None, 500, 400, 1920, 1080),
            (500.0, 400.0),
        )
        # Ölü bölge içindeki hareket yok sayılmalı
        self.assertEqual(
            goreli_imlec_guncelle(301, 200.5, 300, 200, 500, 400, 1920, 1080, olu_bolge_px=2.0),
            (500.0, 400.0),
        )
        # Sağa hareket -> imleç sağa kaymalı ve ekran sınırını aşmamalı
        yeni_x, yeni_y = goreli_imlec_guncelle(
            320,
            200,
            300,
            200,
            500,
            400,
            1920,
            1080,
            hassasiyet_yavas=1.8,
            hassasiyet_hizli=3.8,
            hiz_esigi_px=20.0,
            olu_bolge_px=2.0,
        )
        self.assertAlmostEqual(yeni_x, 500.0 + 20.0 * 3.8)
        self.assertAlmostEqual(yeni_y, 400.0)


if __name__ == "__main__":
    unittest.main()
