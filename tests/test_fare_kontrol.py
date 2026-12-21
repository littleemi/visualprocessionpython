import json
import tempfile
import unittest
from pathlib import Path

from src.fare_kontrol import (
    VARSAYILAN_AYARLAR,
    CiftTikCapasi,
    GizliEkranMotoru,
    HedefKorumaTamponu,
    KayanEkranMotoru,
    KaydirmaMotoru,
    LazerIsaretMotoru,
    OneEuroFiltre,
    TiklamaDurumMakinesi,
    TikVeSurukleKontrolcu,
    TouchpadMotoru,
    ayar_yukle,
    bas_parmak_tetik_orani,
    goreli_imlec_guncelle,
    imlec_yumusat,
    isaret_govde_tik_orani,
    kistirma_orani_hesapla,
    koordinat_esle,
    medyan_konum_hesapla,
    parmak_egimi_hesapla,
    sag_kaydirma_cubugu_bolgesinde_mi,
)


def sahte_el_koordinatlari(
    bas_parmak: tuple[int, int],
    isaret_parmak: tuple[int, int],
    bilek: tuple[int, int] = (200, 300),
    orta_kok: tuple[int, int] = (200, 200),
    isaret_bogum: tuple[int, int] | None = None,
) -> list[list[int]]:
    """Testler için 21 eklem noktalı sahte el koordinat listesi üretir."""
    noktalar = [[i, 0, 0] for i in range(21)]
    noktalar[0] = [0, bilek[0], bilek[1]]
    noktalar[4] = [4, bas_parmak[0], bas_parmak[1]]
    noktalar[7] = (
        [7, isaret_bogum[0], isaret_bogum[1]]
        if isaret_bogum is not None
        else [7, isaret_parmak[0], isaret_parmak[1] + 20]
    )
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
        mesafe, oran, el_boyutu = kistirma_orani_hesapla(yakin)
        self.assertAlmostEqual(mesafe, 25.0)
        self.assertAlmostEqual(oran, 0.25)
        self.assertAlmostEqual(el_boyutu, 100.0)

        # Hızlı tıklama (onay_karesi=1) + oran filtresi + tıklama sonrası kısa kilit testi
        makine = TiklamaDurumMakinesi(
            basla_orani=0.36,
            birak_orani=0.45,
            onay_karesi=1,
            oran_filtre_alpha=1.0,
            sonrasi_kilit_karesi=2,
        )
        self.assertFalse(makine.guncelle(0.55))  # Açık
        self.assertTrue(makine.guncelle(0.30))  # Hızlı ilk kıstırma -> anında TIK!
        self.assertTrue(makine.kilit_aktif)  # Tıklama anında imleç kilitli
        self.assertFalse(makine.guncelle(0.32))  # Hâlâ basılı -> tekrar tıklama
        self.assertFalse(makine.guncelle(0.42))  # Histerezis ara bölgesi
        self.assertFalse(makine.guncelle(0.55))  # Bırakıldı -> kısa bırakma kilidi aktif
        self.assertTrue(makine.kilit_aktif)
        self.assertTrue(makine.guncelle(0.30))  # Hemen ikinci kıstırma (çift tık) -> tekrar TIK!

        # Baş parmak işaret parmağı ucundan uzak ama üst boğuma (7) dokunuyorsa da algılanmalı
        yan_dokunus = sahte_el_koordinatlari(
            (200, 170), (200, 120), isaret_bogum=(215, 170)
        )  # mesafe(4,7) = 15 -> oran = 0.15
        _, yan_oran, _ = kistirma_orani_hesapla(yan_dokunus)
        self.assertAlmostEqual(yan_oran, 0.15)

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

    def test_touchpad_motoru_yumusak_akis_ve_kenar_itmesi(self) -> None:
        motor = TouchpadMotoru(
            el_filtre_min_alpha=0.28,
            el_filtre_max_alpha=0.78,
            hassasiyet_yavas=3.4,
            hassasiyet_hizli=9.5,
            olu_bolge_px=0.7,
            referans_el_boyutu_px=90.0,
            kenar_bolge_x=0.18,
            kenar_bolge_y=0.24,
            kenar_itme_hizi_px=26.0,
        )
        # İlk kare merkezde: konum korunur
        fx, fy, itme = motor.guncelle(
            320.0, 180.0, 960.0, 540.0, 640, 360, 1920, 1080, el_boyutu_px=90.0
        )
        self.assertEqual((fx, fy, itme), (960.0, 540.0, (0.0, 0.0)))

        # Uzak el (küçük el_boyutu_px=60) aynı piksel hareketinde daha fazla ölçek telafisi almalı
        fx_uzak, _, _ = motor.guncelle(
            332.0, 180.0, 960.0, 540.0, 640, 360, 1920, 1080, el_boyutu_px=60.0
        )
        motor.sifirla()
        motor.guncelle(320.0, 180.0, 960.0, 540.0, 640, 360, 1920, 1080, el_boyutu_px=120.0)
        fx_yakin, _, _ = motor.guncelle(
            332.0, 180.0, 960.0, 540.0, 640, 360, 1920, 1080, el_boyutu_px=120.0
        )
        self.assertGreater(fx_uzak, fx_yakin)

        # El kameranın alt kenarına (y=345 / 360) yaklaşınca en alta (y=1079) ulaşmalı
        motor.sifirla()
        fx, fy = 960.0, 700.0
        fx, fy, _ = motor.guncelle(320.0, 345.0, fx, fy, 640, 360, 1920, 1080)
        for _ in range(25):
            fx, fy, (itme_x, itme_y) = motor.guncelle(320.0, 345.0, fx, fy, 640, 360, 1920, 1080)
        self.assertAlmostEqual(itme_x, 0.0)
        self.assertGreater(itme_y, 0.0)
        self.assertEqual(fy, 1079.0)

        # El üst kenara (y=15 / 360) yaklaşınca en üste (y=0) ulaşmalı
        motor.sifirla()
        fx, fy = 960.0, 300.0
        fx, fy, _ = motor.guncelle(320.0, 15.0, fx, fy, 640, 360, 1920, 1080)
        for _ in range(25):
            fx, fy, (_, itme_y) = motor.guncelle(320.0, 15.0, fx, fy, 640, 360, 1920, 1080)
        self.assertLess(itme_y, 0.0)
        self.assertEqual(fy, 0.0)

    def test_touchpad_hizli_gecis_ve_aninda_fren(self) -> None:
        motor = TouchpadMotoru(
            el_filtre_min_alpha=0.35,
            el_filtre_max_alpha=0.88,
            hassasiyet_yavas=3.2,
            hassasiyet_hizli=18.0,
            hiz_esigi_px=14.0,
            olu_bolge_px=0.75,
            durma_esigi_px=1.3,
        )
        # İşaret parmağıyla hızlı 100px savurma (8 kare x 15px) -> en soldan en sağa yaklaşmalı
        fx, fy = 50.0, 540.0
        el_x = 240.0
        fx, fy, _ = motor.guncelle(el_x, 180.0, fx, fy, 640, 360, 1920, 1080, el_boyutu_px=90.0)
        for _ in range(8):
            el_x += 15.0
            fx, fy, _ = motor.guncelle(el_x, 180.0, fx, fy, 640, 360, 1920, 1080, el_boyutu_px=90.0)
        self.assertGreater(fx, 1600.0)

        # Anında fren: parmak durduğu karede (0.2px titreşim) imleç hiç kaymamalı (zero overshoot)
        durdugu_x, durdugu_y = fx, fy
        fx2, fy2, _ = motor.guncelle(
            el_x + 0.2, 180.0, durdugu_x, durdugu_y, 640, 360, 1920, 1080, el_boyutu_px=90.0
        )
        self.assertEqual((fx2, fy2), (durdugu_x, durdugu_y))

    def test_mikro_nisan_ve_parmak_egim_itmesi(self) -> None:
        motor = TouchpadMotoru()
        # Yavaş hassas nişan (1.0px/kare) takılmadan küçük, pürüzsüz adım üretmeli
        fx, fy = 500.0, 500.0
        fx, fy, _ = motor.guncelle(320.0, 180.0, fx, fy, 640, 360, 1920, 1080, el_boyutu_px=90.0)
        fx, fy, _ = motor.guncelle(321.0, 180.0, fx, fy, 640, 360, 1920, 1080, el_boyutu_px=90.0)
        self.assertGreater(fx, 500.0)
        self.assertLess(fx - 500.0, 4.0)

        # İşaret parmağını sağa yatırma (kök=200, uç=280, el_boyutu=100 -> egim_x=0.80)
        el = sahte_el_koordinatlari((190, 200), (280, 180))
        el[5] = [5, 200, 200]
        egim = parmak_egimi_hesapla(el)
        self.assertAlmostEqual(egim[0], 0.80)

        # El ortada sabitken sağa eğimle en sağa (1919) rahatça ulaşmalı
        motor.sifirla()
        fx, fy = 1000.0, 540.0
        fx, fy, _ = motor.guncelle(320.0, 180.0, fx, fy, 640, 360, 1920, 1080, parmak_egimi=egim)
        for _ in range(45):
            fx, fy, (itme_x, _) = motor.guncelle(
                320.0, 180.0, fx, fy, 640, 360, 1920, 1080, parmak_egimi=egim
            )
        self.assertGreater(itme_x, 0.0)
        self.assertEqual(fx, 1919.0)

    def test_cift_tik_capasi_ayni_piksele_oturtur(self) -> None:
        capa = CiftTikCapasi(pencere_sn=0.45, yaricap_px=45.0)
        # 1. tık (400, 300)
        x1, y1, cift1 = capa.tik_coz(400.0, 300.0, simdi=10.0)
        self.assertEqual((x1, y1, cift1), (400.0, 300.0, False))

        # 0.25 sn sonra el 20 px kaymışken 2. tık -> 1. tıkın birebir aynı pikseline oturmalı
        x2, y2, cift2 = capa.tik_coz(418.0, 308.0, simdi=10.25)
        self.assertEqual((x2, y2, cift2), (400.0, 300.0, True))

        # Çift tıktan sonra yeni tek tık kendi konumunda olmalı
        x3, y3, cift3 = capa.tik_coz(418.0, 308.0, simdi=10.40)
        self.assertEqual((x3, y3, cift3), (418.0, 308.0, False))

    def test_one_euro_filtre_ve_kayan_ekran_tam_hakimiyet(self) -> None:
        filtre = OneEuroFiltre(min_cutoff=1.4, beta=0.05)
        self.assertEqual(filtre.uygula(100.0, dt=1 / 30), 100.0)
        # Küçük titreşimi yumuşatmalı
        self.assertLess(filtre.uygula(104.0, dt=1 / 30), 103.5)

        motor = KayanEkranMotoru(
            kutu_genislik_orani=2.4,
            kutu_yukseklik_orani=1.35,
            referans_el_boyutu_px=90.0,
            filtre_min_cutoff=2.0,
            filtre_beta=0.08,
            olu_bolge_px=0.2,
        )
        # İlk karede mevcut fare konumu (960, 540) zıplamadan korunur
        fx, fy = motor.guncelle(320.0, 180.0, 960.0, 540.0, 1920, 1080, el_boyutu_px=90.0)
        self.assertEqual((fx, fy), (960.0, 540.0))

        # Küçük bir hareketle (+110px sağa, +65px aşağı) en sağ alta (~1919, 1079) ulaşmalı
        for _ in range(15):
            fx, fy = motor.guncelle(435.0, 245.0, fx, fy, 1920, 1080, el_boyutu_px=90.0)
        self.assertGreater(fx, 1900.0)
        self.assertGreater(fy, 1060.0)

        # Kutu dışına daha da sağa kayınca kutu elinle birlikte kaymalı (çerçeveden çıkma yok)
        eski_sinir = motor.kutu_sinirlari()
        assert eski_sinir is not None
        fx, fy = motor.guncelle(520.0, 245.0, fx, fy, 1920, 1080, el_boyutu_px=90.0)
        yeni_sinir = motor.kutu_sinirlari()
        assert yeni_sinir is not None
        self.assertGreater(yeni_sinir[2], eski_sinir[2])

        # Aynı noktadan sola küçük hareketle en sol üste (~0, 0) ulaşmalı
        for _ in range(15):
            fx, fy = motor.guncelle(290.0, 100.0, fx, fy, 1920, 1080, el_boyutu_px=90.0)
        self.assertLess(fx, 20.0)
        self.assertLess(fy, 20.0)

    def test_kaydirma_motoru_yon_ve_olu_bolge(self) -> None:
        motor = KaydirmaMotoru(hassasiyet=4.5, olu_bolge_px=1.8, filtre_alpha=1.0)
        self.assertEqual(motor.guncelle(200.0), 0)  # İlk kare
        self.assertEqual(motor.guncelle(201.0), 0)  # Ölü bölge içi -> 0
        # El aşağı hareket ettiğinde (y artar) sayfa aşağı kaymalı (negatif)
        self.assertLess(motor.guncelle(215.0), 0)
        # El yukarı hareket ettiğinde (y azalır) sayfa yukarı kaymalı (pozitif)
        self.assertGreater(motor.guncelle(195.0), 0)

        # Sağ kaydırma çubuğu kilidi yalnızca ekranın en sağ şeridinde aktif olmalı
        self.assertTrue(sag_kaydirma_cubugu_bolgesinde_mi(1910.0, 1920, kilit_genisligi_px=36))
        self.assertFalse(sag_kaydirma_cubugu_bolgesinde_mi(960.0, 1920, kilit_genisligi_px=36))
        self.assertFalse(sag_kaydirma_cubugu_bolgesinde_mi(1800.0, 1920, kilit_genisligi_px=36))

    def test_bas_parmak_tetik_ve_uc_tik_surukleme(self) -> None:
        # İşaret kökü (5)=(200,200), baş parmak (4)=(225,200), el_boyutu=100 -> oran=0.25 (TETİK!)
        el = sahte_el_koordinatlari((225, 200), (200, 100))
        el[5] = [5, 200, 200]
        el[10] = [10, 240, 170]
        _, oran_basili, _ = bas_parmak_tetik_orani(el)
        self.assertAlmostEqual(oran_basili, 0.25)

        # Baş parmak dışarı açık (4)=(130,200) -> mesafe=70 -> oran=0.70 (AÇIK)
        el_acik = sahte_el_koordinatlari((130, 200), (200, 100))
        el_acik[5] = [5, 200, 200]
        el_acik[10] = [10, 240, 170]
        _, oran_acik, _ = bas_parmak_tetik_orani(el_acik)
        self.assertAlmostEqual(oran_acik, 0.70)

        # 3 hızlı tık -> sürükleme tetiklenmeli (tik_sayisi == 3)
        capa = CiftTikCapasi(pencere_sn=0.5, yaricap_px=45.0, uc_tik_penceresi_sn=0.75)
        self.assertEqual(capa.tik_coz_coklu(300.0, 400.0, simdi=1.0), (300.0, 400.0, 1))
        self.assertEqual(capa.tik_coz_coklu(312.0, 405.0, simdi=1.25), (300.0, 400.0, 2))
        self.assertEqual(capa.tik_coz_coklu(315.0, 402.0, simdi=1.50), (300.0, 400.0, 3))

    def test_isaret_govde_tik_ve_sicrama_korumasi(self) -> None:
        # İşaret parmağı gövdesi: (6)=(200,180) .. (7)=(200,140), el_boyutu=100
        # Baş parmak gövde ortasına (210, 160) değince mesafe=10 -> oran=0.10 (< 0.27 -> TIK!)
        el_degdi = sahte_el_koordinatlari((210, 160), (200, 110), isaret_bogum=(200, 140))
        el_degdi[6] = [6, 200, 180]
        _, oran_degdi, _ = isaret_govde_tik_orani(el_degdi)
        self.assertAlmostEqual(oran_degdi, 0.10)

        # Üst gövdeye (7 ile 8 ortası = (200, 125)) küçük dokunuş da algılanmalı
        el_ust_degdi = sahte_el_koordinatlari((212, 125), (200, 110), isaret_bogum=(200, 140))
        el_ust_degdi[6] = [6, 200, 180]
        _, oran_ust, _ = isaret_govde_tik_orani(el_ust_degdi)
        self.assertAlmostEqual(oran_ust, 0.12)

        # Baş parmak dışarı açık (135, 160) -> mesafe=65 -> oran=0.65 (AÇIK)
        el_acik = sahte_el_koordinatlari((135, 160), (200, 110), isaret_bogum=(200, 140))
        el_acik[6] = [6, 200, 180]
        _, oran_acik, _ = isaret_govde_tik_orani(el_acik)
        self.assertAlmostEqual(oran_acik, 0.65)

        # Sıçrama koruması: tek karede 300px hayalet zıplama ekranın öbür ucuna ışınlamamalı
        motor = KayanEkranMotoru(kutu_genislik_orani=2.0, filtre_min_cutoff=1.2, filtre_beta=3.0)
        fx, fy = motor.guncelle(320.0, 180.0, 960.0, 540.0, 1920, 1080, el_boyutu_px=90.0)
        fx_sonra, _ = motor.guncelle(620.0, 180.0, fx, fy, 1920, 1080, el_boyutu_px=90.0)
        self.assertLess(fx_sonra, 1700.0)

        # Çok dar dokun-çek (0.27/0.29) çift tık ve sürüklemede bırakma payı (0.33) testi
        makine = TiklamaDurumMakinesi(
            basla_orani=0.27, birak_orani=0.29, onay_karesi=1, oran_filtre_alpha=0.98
        )
        self.assertTrue(makine.guncelle(0.24))  # 1. küçük dokunuş -> TIK!
        # Çok küçük geri çekme (0.30) ile anında serbest kalmalı (hızlı çift tık için)
        makine.guncelle(0.30)
        self.assertFalse(makine.basili)
        self.assertTrue(makine.guncelle(0.24))  # 2. küçük dokunuş -> anında ÇİFT TIK!
        # Sürükleme aktifken 0.31'de düşürmez, 0.35'te bırakır
        makine.guncelle(0.31, ozel_birak_orani=0.33)
        self.assertTrue(makine.basili)
        makine.guncelle(0.35, ozel_birak_orani=0.33)
        self.assertFalse(makine.basili)

    def test_kayan_ekran_hassas_nisan_ve_ust_cubuk_yardimi(self) -> None:
        motor = KayanEkranMotoru(
            kutu_genislik_orani=1.95,
            kutu_yukseklik_orani=1.1,
            filtre_min_cutoff=1.25,
            filtre_beta=3.2,
            olu_bolge_px=0.5,
            nisan_hiz_esigi_px_sn=180.0,
            nisan_cikis_hiz_px_sn=420.0,
            nisan_carpan=0.42,
            ust_cubuk_yukseklik_px=64,
            ust_cubuk_nisan_carpan=0.34,
        )
        # Üst çubukta (y=20, küçük X tuşu bölgesi) yavaş odaklanma -> NISAN devreye girmeli
        fx, fy = motor.guncelle(320.0, 120.0, 1880.0, 20.0, 1920, 1080, el_boyutu_px=90.0)
        for i in range(6):
            fx, fy = motor.guncelle(
                320.0 + i * 0.2, 120.0, fx, fy, 1920, 1080, dt=1 / 30, el_boyutu_px=90.0
            )
        self.assertTrue(motor.nisan_aktif)

        # Hızlı parmak hareketinde nişan modu anında kapanmalı
        fx, fy = motor.guncelle(360.0, 150.0, fx, fy, 1920, 1080, dt=1 / 30, el_boyutu_px=90.0)
        self.assertFalse(motor.nisan_aktif)

        # Sadece parmak hareketi (±52px yatay, ±32px dikey) ile kol oynatmadan 4 köşeye ulaşım
        kompakt = KayanEkranMotoru(
            kutu_genislik_orani=1.12,
            kutu_yukseklik_orani=0.68,
            kutu_overscan=0.08,
            tamamlama_hizi_px=0.0,
        )
        fx, fy = kompakt.guncelle(320.0, 180.0, 960.0, 540.0, 1920, 1080, el_boyutu_px=90.0)
        for _ in range(20):
            fx, fy = kompakt.guncelle(375.0, 215.0, fx, fy, 1920, 1080, el_boyutu_px=90.0)
        self.assertGreater(fx, 1900.0)
        self.assertGreater(fy, 1060.0)
        # Parmağı sabit tutunca drift (kendi kendine kayma) olmamalı
        fx_sabit, fy_sabit = kompakt.guncelle(
            375.0, 215.0, fx, fy, 1920, 1080, el_boyutu_px=90.0, parmak_egimi=(0.85, 0.4)
        )
        self.assertAlmostEqual(fx_sabit, fx, delta=2.0)
        self.assertAlmostEqual(fy_sabit, fy, delta=2.0)

    def test_gizli_ekran_motoru_birebir_dokunmatik(self) -> None:
        motor = GizliEkranMotoru(
            sol_pay=0.15,
            sag_pay=0.15,
            ust_pay=0.12,
            alt_pay=0.18,
            filtre_min_cutoff=1.4,
            filtre_beta=4.5,
            olu_bolge_px=1.5,
        )
        x1, y1, x2, y2 = motor.aktif_alan_pikselleri(640, 360)
        # Sağ üst köşe (kapatma X tuşu) -> birebir (1919, 0)
        fx, fy = motor.guncelle(float(x2), float(y1), 640, 360, 1920, 1080)
        self.assertEqual((fx, fy), (1919.0, 0.0))

        # Sol üst köşe -> (0, 0)
        motor.sifirla()
        fx, fy = motor.guncelle(float(x1), float(y1), 640, 360, 1920, 1080)
        self.assertEqual((fx, fy), (0.0, 0.0))

        # Sağ alt köşe -> (1919, 1079)
        motor.sifirla()
        fx, fy = motor.guncelle(float(x2), float(y2), 640, 360, 1920, 1080)
        self.assertAlmostEqual(fx, 1919.0, delta=1.5)
        self.assertAlmostEqual(fy, 1079.0, delta=1.5)

    def test_lazer_isaret_motoru_kol_sabitken_dort_kose(self) -> None:
        motor = LazerIsaretMotoru(
            sol_pay=0.2,
            sag_pay=0.2,
            ust_pay=0.18,
            alt_pay=0.2,
            lazer_uzatma_x=3.6,
            lazer_uzatma_y=3.8,
            dikey_ofset_orani=0.36,
            kose_guclendirme=0.25,
        )
        # El/kol kameranın ortasında sabit (kök=320, 230, el_boyutu=90)
        # Parmağı 45° sağ üste (hafifçe dx=+45, dy=-55) doğrult -> tam sağ üst X köşesi (1919, 0)
        fx, fy = motor.guncelle(320.0, 230.0, 365.0, 175.0, 90.0, 640, 360, 1920, 1080)
        self.assertEqual(fx, 1919.0)
        self.assertLess(fy, 40.0)

        # Parmağı 45° sol üste doğrult -> tam sol üst köşe (0, ~0)
        motor.sifirla()
        fx, fy = motor.guncelle(320.0, 230.0, 275.0, 175.0, 90.0, 640, 360, 1920, 1080)
        self.assertEqual(fx, 0.0)
        self.assertLess(fy, 40.0)

        # Parmağı 45° aşağı sağa doğrult -> tam sağ alt görev çubuğu (1919, 1079)
        motor.sifirla()
        fx, fy = motor.guncelle(320.0, 230.0, 365.0, 225.0, 90.0, 640, 360, 1920, 1080)
        self.assertEqual(fx, 1919.0)
        self.assertEqual(fy, 1079.0)

        # Parmağı 45° aşağı sola doğrult -> tam sol alt Başlat menüsü (0, 1079)
        motor.sifirla()
        fx, fy = motor.guncelle(320.0, 230.0, 275.0, 225.0, 90.0, 640, 360, 1920, 1080)
        self.assertEqual(fx, 0.0)
        self.assertEqual(fy, 1079.0)

        # Köşede ve tıklama yaklaşırken küçük parmak titremesi güçlü sönümlenmeli
        motor.sifirla()
        fx0, fy0 = motor.guncelle(320.0, 230.0, 365.0, 175.0, 90.0, 640, 360, 1920, 1080)
        fx1, fy1 = motor.guncelle(
            320.0, 230.0, 362.0, 178.0, 90.0, 640, 360, 1920, 1080, tiklama_yaklasimi=1.0
        )
        self.assertLess(abs(fy1 - fy0), 35.0)

        # Yavaş odaklanmada mikro-nişan (NISAN) devreye girmeli, hızlı harekette anında çıkmalı
        motor.sifirla()
        fx, fy = motor.guncelle(320.0, 230.0, 320.0, 195.0, 90.0, 640, 360, 1920, 1080)
        for i in range(6):
            fx, fy = motor.guncelle(
                320.0, 230.0, 320.0 + i * 0.1, 195.0, 90.0, 640, 360, 1920, 1080, dt=1 / 60
            )
        self.assertTrue(motor.nisan_aktif)

        # Nişan modundan ani parmak yönlendirmesinde 2 kare içinde hedefe (>%70) yetişmeli
        fx_hizli, _ = motor.guncelle(
            320.0, 230.0, 355.0, 195.0, 90.0, 640, 360, 1920, 1080, dt=1 / 30
        )
        fx_hizli, _ = motor.guncelle(
            320.0, 230.0, 355.0, 195.0, 90.0, 640, 360, 1920, 1080, dt=1 / 30
        )
        self.assertFalse(motor.nisan_aktif)
        self.assertGreater(fx_hizli, 1600.0)

        # Lazer hedef noktası nihai imleç konumuyla (1:1) senkron olmalı
        lx1, _, lx2, _ = motor.aktif_alan_pikselleri(640, 360)
        beklenen_hx = lx1 + (fx_hizli / 1919.0) * (lx2 - lx1)
        assert motor.son_isaret_noktasi is not None
        self.assertAlmostEqual(motor.son_isaret_noktasi[0], beklenen_hx, delta=1.0)

        # Hız öngörüsü hızlı savurmada gecikmeyi azaltmalı, tıklama yaklaşımında kapalı kalmalı
        motor_ongorusuz = LazerIsaretMotoru(ongoru_sn=0.0)
        motor_ongorulu = LazerIsaretMotoru(ongoru_sn=0.02)
        motor_ongorusuz.guncelle(320.0, 230.0, 320.0, 195.0, 90.0, 640, 360, 1920, 1080)
        motor_ongorulu.guncelle(320.0, 230.0, 320.0, 195.0, 90.0, 640, 360, 1920, 1080)
        x_baz, _ = motor_ongorusuz.guncelle(
            320.0, 230.0, 342.0, 195.0, 90.0, 640, 360, 1920, 1080, dt=1 / 60
        )
        x_hiz, _ = motor_ongorulu.guncelle(
            320.0, 230.0, 342.0, 195.0, 90.0, 640, 360, 1920, 1080, dt=1 / 60
        )
        self.assertGreater(x_hiz, x_baz)

        # Medyan konum: tek karelik 80px sıçramayı elemeli
        mx, my = medyan_konum_hesapla([(500.0, 20.0), (502.0, 21.0), (580.0, 95.0), (501.0, 20.0)])
        self.assertAlmostEqual(mx, 501.5)
        self.assertAlmostEqual(my, 20.5)

    def test_hedef_koruma_tamponu_tiklama_geri_tepmesini_iptal_eder(self) -> None:
        tampon = HedefKorumaTamponu(pencere_sn=0.18, guvenli_oran=0.34, max_duzeltme_px=85.0)
        # Kullanıcı X tuşuna (1900, 18) kararlı nişan alırken baş parmak henüz açık (0.48 -> 0.38)
        tampon.kaydet(1.00, 1900.0, 18.0, 0.48)
        tampon.kaydet(1.02, 1901.0, 18.0, 0.44)
        tampon.kaydet(1.04, 1900.0, 19.0, 0.38)
        # Baş parmak gövdeye kapanırken işaret parmağı 32px kayıyor (recoil)
        tampon.kaydet(1.06, 1882.0, 34.0, 0.31)
        tampon.kaydet(1.08, 1872.0, 42.0, 0.26)

        hx, hy = tampon.kararli_hedef_bul(1.09, 1872.0, 42.0)
        self.assertAlmostEqual(hx, 1900.0, delta=1.5)
        self.assertAlmostEqual(hy, 18.0, delta=1.5)

        # Çok uzak hızlı savurma (>85px) sonrası tıklamada eski yere ışınlanmamalı
        tampon.sifirla()
        tampon.kaydet(2.00, 300.0, 300.0, 0.50)
        tampon.kaydet(2.04, 1500.0, 600.0, 0.29)
        tampon.kaydet(2.06, 1505.0, 602.0, 0.26)
        hx2, hy2 = tampon.kararli_hedef_bul(2.07, 1505.0, 602.0)
        self.assertGreater(hx2, 1450.0)
        self.assertGreater(hy2, 580.0)

    def test_lazer_insan_eli_titreme_toleransi_ve_cok_eklem(self) -> None:
        motor = LazerIsaretMotoru(titreme_yaricap_px=5.5, yumusak_gecis_px=18.0)
        # Sabit dururken elin doğal ufak titremesi (±0.35 px) imleci hiç oynatmamalı
        x0, y0 = motor.guncelle(
            320.0,
            230.0,
            320.0,
            195.0,
            90.0,
            640,
            360,
            1920,
            1080,
            eklem6=(320.0, 213.2),
            eklem7=(320.0, 203.05),
        )
        for i in range(10):
            titreme = 0.35 if i % 2 == 0 else -0.35
            fx, fy = motor.guncelle(
                320.0,
                230.0,
                320.0 + titreme,
                195.0 - titreme,
                90.0,
                640,
                360,
                1920,
                1080,
                dt=1 / 60,
                eklem6=(320.0, 213.2),
                eklem7=(320.0, 203.05),
            )
            self.assertEqual((fx, fy), (x0, y0))

        # Çok-eklemli (5-6-7-8) eksen, sadece uçtaki (8) sıçramayı tek-ekleme göre azaltmalı
        m_tek = LazerIsaretMotoru(titreme_yaricap_px=0.0, olu_bolge_px=0.0)
        m_cok = LazerIsaretMotoru(titreme_yaricap_px=0.0, olu_bolge_px=0.0)
        x_t0, _ = m_tek.guncelle(320.0, 230.0, 320.0, 195.0, 90.0, 640, 360, 1920, 1080)
        x_c0, _ = m_cok.guncelle(
            320.0,
            230.0,
            320.0,
            195.0,
            90.0,
            640,
            360,
            1920,
            1080,
            eklem6=(320.0, 213.2),
            eklem7=(320.0, 203.05),
        )
        # Sadece uç (8) 4px saparken gövde (6, 7) sabit
        x_t1, _ = m_tek.guncelle(320.0, 230.0, 324.0, 195.0, 90.0, 640, 360, 1920, 1080, dt=1 / 60)
        x_c1, _ = m_cok.guncelle(
            320.0,
            230.0,
            324.0,
            195.0,
            90.0,
            640,
            360,
            1920,
            1080,
            dt=1 / 60,
            eklem6=(320.0, 213.2),
            eklem7=(320.0, 203.05),
        )
        self.assertLess(abs(x_c1 - x_c0), abs(x_t1 - x_t0))

        # El kameradan biraz uzaklaşınca (el_boyutu=68) mesafe telafisi yine sağ kenara eriştirmeli
        m_uzak = LazerIsaretMotoru()
        fx_uzak, _ = m_uzak.guncelle(320.0, 230.0, 354.0, 195.0, 68.0, 640, 360, 1920, 1080)
        self.assertGreater(fx_uzak, 1850.0)

        # Tek-kare hayalet sıçrama koruması: 1 karede ekranın öbür ucuna uçmamalı
        m_koruma = LazerIsaretMotoru()
        x_bas, _ = m_koruma.guncelle(320.0, 230.0, 320.0, 195.0, 90.0, 640, 360, 1920, 1080)
        x_sicra, _ = m_koruma.guncelle(
            320.0, 230.0, 460.0, 195.0, 90.0, 640, 360, 1920, 1080, dt=1 / 60
        )
        self.assertLess(abs(x_sicra - x_bas), 500.0)

    def test_tik_ve_surukle_kontrolcu_cift_tik_asla_tasimaya_gecmez(self) -> None:
        kontrol = TikVeSurukleKontrolcu(
            surukleme_baslama_sn=0.55,
            cift_tik_penceresi_sn=0.65,
            cift_tik_yaricap_px=70.0,
        )
        # 1. kısa dokun-bırak: basınca henüz sürükleme açılmaz, bırakınca temiz 'sol_tik' gelir
        olay, _, _ = kontrol.guncelle(True, 400.0, 300.0, simdi=1.00)
        self.assertIsNone(olay)
        self.assertTrue(kontrol.kilit_aktif)
        self.assertFalse(kontrol.surukleme_aktif)
        olay, x1, y1 = kontrol.guncelle(False, 405.0, 302.0, simdi=1.12)
        self.assertEqual((olay, x1, y1), ("sol_tik", 400.0, 300.0))

        # 2. dokunuş (0.25 sn sonra, 20 px kaymış): anında 1. piksele çivili 'cift_tik'
        olay, x2, y2 = kontrol.guncelle(True, 418.0, 310.0, simdi=1.37)
        self.assertEqual((olay, x2, y2), ("cift_tik", 400.0, 300.0))
        # 2. dokunuş uzun tutulsa bile asla sürüklemeye geçmemeli!
        olay, _, _ = kontrol.guncelle(True, 450.0, 340.0, simdi=2.20)
        self.assertIsNone(olay)
        self.assertFalse(kontrol.surukleme_aktif)
        olay, _, _ = kontrol.guncelle(False, 450.0, 340.0, simdi=2.25)
        self.assertIsNone(olay)

        # Bilinçli uzun tutma (>= 0.55 sn): 'surukle_basla' -> bırakınca 'surukle_bitir'
        olay, _, _ = kontrol.guncelle(True, 800.0, 500.0, simdi=4.00)
        self.assertIsNone(olay)
        olay, sx, sy = kontrol.guncelle(True, 810.0, 510.0, simdi=4.60)
        self.assertEqual((olay, sx, sy), ("surukle_basla", 800.0, 500.0))
        self.assertTrue(kontrol.surukleme_aktif)
        olay, _, _ = kontrol.guncelle(False, 920.0, 510.0, simdi=5.10)
        self.assertEqual(olay, "surukle_bitir")
        self.assertFalse(kontrol.surukleme_aktif)


if __name__ == "__main__":
    unittest.main()
