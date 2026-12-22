from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from typing import Any

import cv2

# Doğrudan `python src/kamera.py` ile çalıştırıldığında da `src.*` importlarının çalışmasını sağlar
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.el_durumu import (
    GEZINME_HAREKET_ADLARI,
    DurumKararlilikFiltresi,
    dinamik_durum_belirle,
    parmak_durumlari_bul,
)
from src.el_takibi import ElBulucu
from src.fare_kontrol import (
    GizliEkranMotoru,
    HedefKorumaTamponu,
    KayanEkranMotoru,
    KaydirmaMotoru,
    LazerIsaretMotoru,
    SistemFaresi,
    TiklamaDurumMakinesi,
    TikVeSurukleKontrolcu,
    TouchpadMotoru,
    ayar_yukle,
    imlec_yumusat,
    isaret_govde_tik_orani,
    koordinat_esle,
    parmak_egimi_hesapla,
    sag_kaydirma_cubugu_bolgesinde_mi,
)


def _sistem_komut_yoneticisi_olustur() -> tuple[Any | None, bool]:
    """`src.komutlar` paketi projede mevcutsa tak-çalıştır olarak yükler, yoksa None döner.

    Lazer fare ve tıklama ergonomisinin açılışta etkilenmemesi için kapalı (False) başlar;
    kullanıcı çalışma anında 'c' tuşuyla sistem/medya jest komutlarını açıp kapatabilir.
    """
    try:
        from src.komutlar.komut_yoneticisi import KomutYoneticisi, komut_ayari_yukle
    except ImportError:
        return None, False

    ayarlar = komut_ayari_yukle()
    return KomutYoneticisi(ayarlar=ayarlar), False


def _macos_erisilebilirlik_uyarisi_kontrol_et() -> None:
    try:
        from src.komutlar.komut_yurutucu import macos_erisilebilirlik_izni_var_mi
    except ImportError:
        return

    if not macos_erisilebilirlik_izni_var_mi():
        print(
            "[UYARI] macOS Erisilebilirlik izni kapali! Tiklama ve klavye kisayollari calismaz.\n"
            "        Sistem Ayarlari -> Gizlilik ve Guvenlik -> Erisilebilirlik "
            "altindan Terminali acin."
        )


def _kamera_ac(
    cihaz_indeksi: int, genislik: int, yukseklik: int, hedef_fps: int = 60
) -> cv2.VideoCapture:
    """Windows'ta MJPG + 60 FPS DirectShow (CAP_DSHOW) dener, gerekirse varsayılana düşer."""
    if sys.platform == "win32":
        kamera = cv2.VideoCapture(cihaz_indeksi, cv2.CAP_DSHOW)
        if not kamera.isOpened():
            kamera.release()
            kamera = cv2.VideoCapture(cihaz_indeksi)
    else:
        kamera = cv2.VideoCapture(cihaz_indeksi)

    if not kamera.isOpened():
        raise RuntimeError("Kamera açılamadı. Cihaz indeksini ve izinleri kontrol edin.")

    kamera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    # 60 FPS web kameraları için MJPG sıkıştırma isteği (desteklemiyorsa kamera yok sayar)
    kamera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    kamera.set(cv2.CAP_PROP_FRAME_WIDTH, genislik)
    kamera.set(cv2.CAP_PROP_FRAME_HEIGHT, yukseklik)
    kamera.set(cv2.CAP_PROP_FPS, hedef_fps)
    return kamera


class KareYakalayici:
    """Kamerayı arka plan thread'inde okur; yeni kare geldiği an Event ile 0 ms'de uyandırır."""

    def __init__(self, kamera: cv2.VideoCapture) -> None:
        self._kamera = kamera
        self._kilit = threading.Lock()
        self._durdur = threading.Event()
        self._yeni_kare = threading.Event()
        self._kare = None
        self._kare_no = 0
        self._basarili = False
        self._thread = threading.Thread(target=self._okuma_dongusu, daemon=True)
        self._thread.start()

    def _okuma_dongusu(self) -> None:
        while not self._durdur.is_set():
            ok, kare = self._kamera.read()
            if not ok:
                with self._kilit:
                    self._basarili = False
                self._yeni_kare.set()
                break
            with self._kilit:
                self._kare = kare
                self._kare_no += 1
                self._basarili = True
            self._yeni_kare.set()

    def en_son_kare(
        self, son_kare_no: int = -1, bekle_sn: float = 0.015
    ) -> tuple[bool, object, int]:
        """Yalnızca yeni kamera karesi geldiğinde döner; eski kareyle filtreyi bozmaz."""
        if self._kare_no == son_kare_no:
            self._yeni_kare.wait(timeout=bekle_sn)
        self._yeni_kare.clear()
        with self._kilit:
            if not self._basarili or self._kare is None or self._kare_no == son_kare_no:
                return False, None, self._kare_no
            # cv2.flip yeni dizi ürettiği için burada ekstra tam kare kopyası yapılmaz
            return True, self._kare, self._kare_no

    def kapat(self) -> None:
        self._durdur.set()
        self._yeni_kare.set()
        self._thread.join(timeout=1.0)
        self._kamera.release()


def _komut_rehberi_ciz(
    kare,
    durdurma_kodu: str,
    kaydirma_kodu: str,
    sistem_komutlar_mevcut: bool = False,
    sistem_komutlar_aktif: bool = False,
) -> None:
    """Sol alt köşeye aktif el hareketi rehberini çizer."""
    yukseklik = kare.shape[0]
    satirlar: list[str] = []
    if kaydirma_kodu:
        satirlar.append(
            f"{GEZINME_HAREKET_ADLARI.get(kaydirma_kodu, kaydirma_kodu)} -> Sayfa Kaydir"
        )
    if durdurma_kodu:
        satirlar.append(
            f"{GEZINME_HAREKET_ADLARI.get(durdurma_kodu, durdurma_kodu)} -> Imlec Durdur"
        )
    satirlar.append("Govde Dokun: Tik/Cift Tik | Tut: Tasi")
    if sistem_komutlar_mevcut:
        if sistem_komutlar_aktif:
            satirlar.append(
                "Jest ('c'): Orta-Kistir SagTik | Basparmak Ses | Yumruk Medya | Boynuz SS"
            )
        else:
            satirlar.append("Jest Komutlari: KAPALI ('c' ile ac)")
    baslangic_y = max(84, yukseklik - 17 * len(satirlar) - 12)
    for i, satir in enumerate(satirlar):
        cv2.putText(
            kare,
            satir,
            (10, baslangic_y + i * 17),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.44,
            (225, 225, 225),
            1,
            cv2.LINE_AA,
        )


def _kenar_itme_gostergesi_ciz(kare, itme_x: float, itme_y: float) -> None:
    """El kenar hızlandırma bölgesindeyken ilgili kenarda ince görsel çizgi gösterir."""
    h, w, _ = kare.shape
    renk = (0, 180, 255)
    kalinlik = 6
    if itme_x < -0.5:
        cv2.line(kare, (0, 0), (0, h), renk, kalinlik)
    elif itme_x > 0.5:
        cv2.line(kare, (w - 1, 0), (w - 1, h), renk, kalinlik)
    if itme_y < -0.5:
        cv2.line(kare, (0, 0), (w, 0), renk, kalinlik)
    elif itme_y > 0.5:
        cv2.line(kare, (0, h - 1), (w, h - 1), renk, kalinlik)


def _kaydirma_gostergesi_ciz(kare, el_y: float, miktar: int) -> None:
    """4 parmak sayfa kaydırma modunda sağ kenarda dikey canlı kaydırma çubuğu gösterir."""
    h, w, _ = kare.shape
    x = w - 18
    cv2.line(kare, (x, 45), (x, h - 45), (90, 90, 90), 6)
    isaret_y = int(max(50, min(h - 50, el_y)))
    renk = (0, 255, 160) if miktar > 0 else ((0, 180, 255) if miktar < 0 else (200, 200, 200))
    cv2.circle(kare, (x, isaret_y), 9, renk, cv2.FILLED)


def main() -> None:
    ayarlar = ayar_yukle()
    kamera_ayari = ayarlar["kamera"]
    el_ayari = ayarlar["el_takibi"]
    fare_ayari = ayarlar["fare_kontrol"]
    komut_ayari = ayarlar["komutlar"]

    hedef_fps = max(30, int(kamera_ayari.get("hedef_fps", 60)))
    islem_genislik = int(kamera_ayari.get("islem_genislik", 320))

    kamera_ham = _kamera_ac(
        int(kamera_ayari["cihaz_indeksi"]),
        int(kamera_ayari["genislik"]),
        int(kamera_ayari["yukseklik"]),
        hedef_fps=hedef_fps,
    )
    yakalayici = KareYakalayici(kamera_ham)

    bulucu = ElBulucu(
        max_el_sayisi=int(el_ayari["max_el_sayisi"]),
        model_karmasikligi=int(el_ayari["model_karmasikligi"]),
        min_tespit_guveni=float(el_ayari["min_tespit_guveni"]),
        min_takip_guveni=float(el_ayari["min_takip_guveni"]),
    )

    fare = SistemFaresi(failsafe=bool(fare_ayari["failsafe"]))
    ekran_genislik, ekran_yukseklik = fare.ekran_boyutu()

    kontrol_tipi = str(fare_ayari.get("kontrol_tipi", "lazer_isaret")).lower()
    imlec_noktasi = int(fare_ayari["imlec_noktasi"])
    cerceve_payi_x = int(fare_ayari["cerceve_payi_x"])
    cerceve_payi_y = int(fare_ayari["cerceve_payi_y"])
    min_alpha = float(fare_ayari["min_yumusatma"])
    max_alpha = float(fare_ayari["max_yumusatma"])
    hiz_esigi_px = float(fare_ayari["hiz_esigi_px"])
    olu_bolge_px = float(fare_ayari["olu_bolge_px"])
    sabitleme_orani = float(fare_ayari["tiklama_sabitleme_orani"])
    tiklama_yavaslatma_orani = float(fare_ayari.get("tiklama_yavaslatma_orani", 0.3))
    tiklama_yaklasim_baslangic = float(fare_ayari.get("tiklama_yaklasim_baslangic", 0.4))
    tiklama_basla_orani = float(fare_ayari["tiklama_basla_orani"])
    surukleme_baslama_sn = float(fare_ayari.get("surukleme_baslama_sn", 0.6))
    surukleme_birak_orani = float(fare_ayari.get("surukleme_birak_orani", 0.33))
    cubuk_kilit_genisligi_px = int(fare_ayari.get("cubuk_kilit_genisligi_px", 36))
    el_kayip_toleransi = int(fare_ayari["el_kayip_tolerans_karesi"])
    cizim_goster = bool(kamera_ayari["cizim_goster"])

    lazer_isaret = LazerIsaretMotoru(
        sol_pay=float(fare_ayari.get("ekran_sol_pay", 0.24)),
        sag_pay=float(fare_ayari.get("ekran_sag_pay", 0.24)),
        ust_pay=float(fare_ayari.get("ekran_ust_pay", 0.25)),
        alt_pay=float(fare_ayari.get("ekran_alt_pay", 0.25)),
        lazer_uzatma_x=float(fare_ayari.get("lazer_uzatma_x", 2.6)),
        lazer_uzatma_y=float(fare_ayari.get("lazer_uzatma_y", 3.0)),
        dikey_ofset_orani=float(fare_ayari.get("lazer_dikey_ofset_orani", 0.34)),
        kose_guclendirme=float(fare_ayari.get("lazer_kose_guclendirme", 0.25)),
        kose_stabilizasyon=float(fare_ayari.get("lazer_kose_stabilizasyon", 0.45)),
        on_filtre_cutoff=float(fare_ayari.get("lazer_on_filtre_cutoff", 0.0)),
        on_filtre_beta=float(fare_ayari.get("lazer_on_filtre_beta", 0.0)),
        nisan_hiz_px_sn=float(fare_ayari.get("lazer_nisan_hiz_px_sn", 180.0)),
        nisan_cikis_px_sn=float(fare_ayari.get("lazer_nisan_cikis_px_sn", 320.0)),
        nisan_carpan=float(fare_ayari.get("lazer_nisan_carpan", 0.55)),
        ongoru_sn=float(fare_ayari.get("lazer_ongoru_sn", 0.0)),
        titreme_yaricap_px=float(fare_ayari.get("lazer_titreme_yaricap_px", 4.5)),
        yumusak_gecis_px=float(fare_ayari.get("lazer_yumusak_gecis_px", 14.0)),
        referans_el_boyutu_px=float(fare_ayari.get("referans_el_boyutu_px", 90.0)),
        filtre_min_cutoff=float(fare_ayari.get("filtre_min_cutoff", 0.85)),
        filtre_beta=float(fare_ayari.get("filtre_beta", 4.2)),
        olu_bolge_px=float(fare_ayari.get("ekran_olu_bolge_px", 2.0)),
    )
    gizli_ekran = GizliEkranMotoru(
        sol_pay=float(fare_ayari.get("ekran_sol_pay", 0.15)),
        sag_pay=float(fare_ayari.get("ekran_sag_pay", 0.15)),
        ust_pay=float(fare_ayari.get("ekran_ust_pay", 0.12)),
        alt_pay=float(fare_ayari.get("ekran_alt_pay", 0.18)),
        filtre_min_cutoff=float(fare_ayari.get("filtre_min_cutoff", 1.4)),
        filtre_beta=float(fare_ayari.get("filtre_beta", 4.5)),
        olu_bolge_px=float(fare_ayari.get("ekran_olu_bolge_px", 1.5)),
    )

    kayan_ekran = KayanEkranMotoru(
        kutu_genislik_orani=float(fare_ayari.get("kutu_genislik_orani", 1.12)),
        kutu_yukseklik_orani=float(fare_ayari.get("kutu_yukseklik_orani", 0.68)),
        kutu_overscan=float(fare_ayari.get("kutu_overscan", 0.08)),
        referans_el_boyutu_px=float(fare_ayari.get("referans_el_boyutu_px", 90.0)),
        filtre_min_cutoff=float(fare_ayari.get("filtre_min_cutoff", 1.0)),
        filtre_beta=float(fare_ayari.get("filtre_beta", 2.2)),
        olu_bolge_px=float(fare_ayari.get("ekran_olu_bolge_px", 1.5)),
        nisan_hiz_esigi_px_sn=float(fare_ayari.get("nisan_hiz_esigi_px_sn", 160.0)),
        nisan_cikis_hiz_px_sn=float(fare_ayari.get("nisan_cikis_hiz_px_sn", 340.0)),
        nisan_carpan=float(fare_ayari.get("nisan_carpan", 0.6)),
        ust_cubuk_yukseklik_px=int(fare_ayari.get("ust_cubuk_yukseklik_px", 64)),
        ust_cubuk_nisan_carpan=float(fare_ayari.get("ust_cubuk_nisan_carpan", 0.52)),
        egim_esik_x=float(fare_ayari.get("egim_esik_x", 0.52)),
        egim_esik_y_asagi=float(fare_ayari.get("egim_esik_y_asagi", 0.22)),
        tamamlama_hizi_px=float(fare_ayari.get("tamamlama_hizi_px", 0.0)),
    )
    touchpad = TouchpadMotoru(
        el_filtre_min_alpha=float(fare_ayari.get("el_filtre_min_alpha", 0.4)),
        el_filtre_max_alpha=float(fare_ayari.get("el_filtre_max_alpha", 0.9)),
        hassasiyet_yavas=float(fare_ayari.get("goreli_hassasiyet_yavas", 1.4)),
        hassasiyet_hizli=float(fare_ayari.get("goreli_hassasiyet_hizli", 24.0)),
        hiz_esigi_px=float(fare_ayari.get("goreli_hiz_esigi_px", 9.5)),
        olu_bolge_px=olu_bolge_px,
        durma_esigi_px=float(fare_ayari.get("durma_esigi_px", 0.45)),
        dikey_carpan=float(fare_ayari.get("dikey_carpan", 1.2)),
        referans_el_boyutu_px=float(fare_ayari.get("referans_el_boyutu_px", 90.0)),
        kenar_bolge_x=float(fare_ayari.get("kenar_bolge_x", 0.16)),
        kenar_bolge_y=float(fare_ayari.get("kenar_bolge_y", 0.22)),
        kenar_itme_hizi_px=float(fare_ayari.get("kenar_itme_hizi_px", 32.0)),
        egim_esik_x=float(fare_ayari.get("egim_esik_x", 0.48)),
        egim_esik_y_asagi=float(fare_ayari.get("egim_esik_y_asagi", 0.18)),
        egim_itme_hizi_px=float(fare_ayari.get("egim_itme_hizi_px", 34.0)),
    )
    kaydirma_motoru = KaydirmaMotoru(
        hassasiyet=float(fare_ayari.get("kaydirma_hassasiyet", 9.0)),
        olu_bolge_px=float(fare_ayari.get("kaydirma_olu_bolge_px", 1.2)),
    )
    durum_filtresi = DurumKararlilikFiltresi(
        onay_karesi=int(fare_ayari.get("durum_kararlilik_karesi", 3)),
        baslangic="fare",
    )

    tiklama = TiklamaDurumMakinesi(
        basla_orani=float(fare_ayari["tiklama_basla_orani"]),
        birak_orani=float(fare_ayari["tiklama_birak_orani"]),
        onay_karesi=int(fare_ayari["tiklama_onay_karesi"]),
        oran_filtre_alpha=float(fare_ayari.get("tiklama_oran_filtre_alpha", 0.9)),
        sonrasi_kilit_karesi=int(fare_ayari.get("tiklama_sonrasi_kilit_karesi", 3)),
    )
    tik_surukle = TikVeSurukleKontrolcu(
        surukleme_baslama_sn=surukleme_baslama_sn,
        cift_tik_penceresi_sn=float(fare_ayari.get("cift_tik_penceresi_sn", 0.65)),
        cift_tik_yaricap_px=float(fare_ayari.get("cift_tik_yaricap_px", 70.0)),
    )
    imlec_durdurma_kodu = str(komut_ayari.get("imlec_durdurma_kodu", "11111")).strip()
    kaydirma_kodu = str(komut_ayari.get("kaydirma_kodu", "01111")).strip()

    sistem_komut_yoneticisi, sistem_komutlar_aktif = _sistem_komut_yoneticisi_olustur()
    if sistem_komut_yoneticisi is not None:
        sistem_komutlar_aktif = bool(
            sistem_komut_yoneticisi.ayarlar.get("genel", {}).get("aktif", True)
        )

    onceki_x: float | None = None
    onceki_y: float | None = None
    hedef_koruma = HedefKorumaTamponu(
        pencere_sn=float(fare_ayari.get("tiklama_hedef_pencere_sn", 0.18)),
        guvenli_oran=float(fare_ayari.get("tiklama_hedef_guvenli_oran", 0.32)),
    )
    cubuk_kilidi_x: float | None = None
    kayip_kare_sayaci = 0
    gecis_bekleme_karesi = 0
    son_acilan_metin = ""
    son_acilan_bitis = 0.0
    son_tik_bitis = 0.0
    son_tik_etiketi = "SOL TIK!"
    duraklatildi = False
    son_islenen_kare_no = -1
    onceki_zaman = time.perf_counter()
    fps_yumusak = float(hedef_fps)

    print("Dinamik El Kontrol Sistemi devrede!")
    _macos_erisilebilirlik_uyarisi_kontrol_et()
    print("Isaret: Fare + Tik/Surukle | 4 Parmak: Kaydir | Acik Avuc: Durdur")
    if sistem_komut_yoneticisi is not None:
        print("Jest Komutlari ('c'): Orta-Kistir SagTik | Yumruk Medya | Basparmak Ses | Boynuz SS")
        print("Kisayollar -> Duraklat: 'p' | Jest Komut: 'c' | Cizim/Rehber: 'd' | Cikis: 'q'")
    else:
        print("Kisayollar -> Duraklat: 'p' | Cizim/Rehber: 'd' | Cikis: 'q'")

    try:
        while True:
            basarili_mi, kare, kare_no = yakalayici.en_son_kare(
                son_kare_no=son_islenen_kare_no, bekle_sn=0.015
            )
            if not basarili_mi or kare is None:
                tus = cv2.waitKey(1) & 0xFF
                if tus == ord("q"):
                    break
                continue

            son_islenen_kare_no = kare_no
            kare = cv2.flip(kare, 1)
            gercek_yukseklik, gercek_genislik, _ = kare.shape
            simdi = time.perf_counter()
            dt = max(simdi - onceki_zaman, 1e-4)

            aktif_etiket = "HAZIR"
            aktif_renk = (0, 255, 0)

            if not duraklatildi:
                # Önce yalnızca tespit + imleç hareketi; iskelet çizimi imleç taşındıktan sonra
                kare = bulucu.elleri_bul(kare, cizim_yap=False, islem_genislik=islem_genislik)
                koordinatlar = bulucu.pozisyon_bul_hassas(kare)

                if len(koordinatlar) >= 21:
                    kayip_kare_sayaci = 0
                    sol_etkilesim_aktif = (
                        fare.sol_basili or tik_surukle.surukleme_aktif or tiklama.basili
                    )
                    jest_aktif = False
                    jest_son_etiketi: str | None = None
                    if sistem_komut_yoneticisi is not None and sistem_komutlar_aktif:
                        if sol_etkilesim_aktif:
                            sistem_komut_yoneticisi.sifirla()
                        else:
                            if (
                                sistem_komut_yoneticisi.son_jest == "orta_kistirma"
                                and onceki_x is not None
                                and onceki_y is not None
                            ):
                                kx, ky = hedef_koruma.kararli_hedef_bul(simdi, onceki_x, onceki_y)
                                onceki_x, onceki_y = kx, ky
                                fare.tasi(kx, ky)
                            tetiklenen_jest_komut = sistem_komut_yoneticisi.isle(
                                koordinatlar, simdi=time.monotonic()
                            )
                            if tetiklenen_jest_komut is not None:
                                son_acilan_metin = f"KOMUT: {tetiklenen_jest_komut}"
                                son_acilan_bitis = simdi + 1.5
                                print(f"[JEST KOMUT] {tetiklenen_jest_komut}")
                            jest_aktif = sistem_komut_yoneticisi.imlec_kilitli_mi
                            jest_son_etiketi = sistem_komut_yoneticisi.son_jest

                    davranis = "jest"
                    if not jest_aktif:
                        parmak_kodu = parmak_durumlari_bul(koordinatlar)
                        ham_davranis = dinamik_durum_belirle(
                            parmak_kodu,
                            imlec_durdurma_kodu=imlec_durdurma_kodu,
                            kaydirma_kodu=kaydirma_kodu,
                        )
                        # Sürükleme aktifken el şekli değişse bile parmak bırakılana kadar kesme
                        davranis = (
                            "fare" if fare.sol_basili else durum_filtresi.guncelle(ham_davranis)
                        )

                    if davranis == "jest":
                        tiklama.sifirla()
                        kaydirma_motoru.sifirla()
                        imlec_fx = koordinatlar[imlec_noktasi][1]
                        imlec_fy = koordinatlar[imlec_noktasi][2]
                        _, _, el_boyutu = isaret_govde_tik_orani(koordinatlar)
                        if onceki_x is None or onceki_y is None:
                            onceki_x, onceki_y = fare.imlec_konumu()
                        if kontrol_tipi == "lazer_isaret":
                            lazer_isaret.guncelle(
                                koordinatlar[5][1],
                                koordinatlar[5][2],
                                imlec_fx,
                                imlec_fy,
                                el_boyutu,
                                gercek_genislik,
                                gercek_yukseklik,
                                ekran_genislik,
                                ekran_yukseklik,
                                dt=dt,
                                hareket_izni=False,
                                eklem6=(koordinatlar[6][1], koordinatlar[6][2]),
                                eklem7=(koordinatlar[7][1], koordinatlar[7][2]),
                            )
                        elif kontrol_tipi == "gizli_ekran":
                            gizli_ekran.guncelle(
                                imlec_fx,
                                imlec_fy,
                                gercek_genislik,
                                gercek_yukseklik,
                                ekran_genislik,
                                ekran_yukseklik,
                                dt=dt,
                                hareket_izni=False,
                            )
                        elif kontrol_tipi == "kayan_ekran":
                            kayan_ekran.guncelle(
                                imlec_fx,
                                imlec_fy,
                                onceki_x,
                                onceki_y,
                                ekran_genislik,
                                ekran_yukseklik,
                                dt=dt,
                                hareket_izni=False,
                                el_boyutu_px=el_boyutu,
                            )
                        else:
                            touchpad.guncelle(
                                imlec_fx,
                                imlec_fy,
                                onceki_x,
                                onceki_y,
                                gercek_genislik,
                                gercek_yukseklik,
                                ekran_genislik,
                                ekran_yukseklik,
                                hareket_izni=False,
                                el_boyutu_px=el_boyutu,
                            )
                        aktif_etiket = f"JEST: {jest_son_etiketi}"
                        aktif_renk = (255, 220, 0)
                        if cizim_goster:
                            cv2.putText(
                                kare,
                                f"Jest: {jest_son_etiketi or '-'}",
                                (gercek_genislik - 155, 52),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.5,
                                (255, 220, 0),
                                1,
                                cv2.LINE_AA,
                            )

                    elif davranis == "kaydirma":
                        # 4 parmak (01111): elin dikey hareketiyle sayfa kaydır
                        fare.sol_birak()
                        gizli_ekran.sifirla()
                        lazer_isaret.sifirla()
                        kayan_ekran.sifirla()
                        touchpad.sifirla()
                        tiklama.sifirla()
                        tik_surukle.sifirla()
                        if sistem_komut_yoneticisi is not None and sistem_komutlar_aktif:
                            sistem_komut_yoneticisi.sifirla()
                        hedef_koruma.sifirla()
                        onceki_x, onceki_y = None, None
                        gecis_bekleme_karesi = 2

                        kaydirma_miktari = kaydirma_motoru.guncelle(koordinatlar[9][2])
                        if kaydirma_miktari != 0:
                            fare.kaydir(kaydirma_miktari)
                        if cizim_goster:
                            _kaydirma_gostergesi_ciz(kare, koordinatlar[9][2], kaydirma_miktari)

                        yon = (
                            "YUKARI"
                            if kaydirma_miktari > 0
                            else ("ASAGI" if kaydirma_miktari < 0 else "HAZIR")
                        )
                        aktif_etiket = f"SAYFA KAYDIR ({yon})"
                        aktif_renk = (255, 180, 0)

                    elif davranis == "duraklat":
                        fare.sol_birak()
                        gizli_ekran.sifirla()
                        lazer_isaret.sifirla()
                        kayan_ekran.sifirla()
                        touchpad.sifirla()
                        kaydirma_motoru.sifirla()
                        tiklama.sifirla()
                        tik_surukle.sifirla()
                        hedef_koruma.sifirla()
                        onceki_x, onceki_y = None, None
                        gecis_bekleme_karesi = 2
                        aktif_etiket = "IMLEC DURDU"
                        aktif_renk = (0, 220, 255)

                    else:
                        # Dinamik fare + anında sol/çift tık + basılı tutarak sürükle-bırak
                        kaydirma_motoru.sifirla()
                        aktif_etiket = "FARE"
                        aktif_renk = (0, 255, 0)

                        imlec_fx = koordinatlar[imlec_noktasi][1]
                        imlec_fy = koordinatlar[imlec_noktasi][2]
                        imlec_x, imlec_y = int(round(imlec_fx)), int(round(imlec_fy))
                        govde_alt = (
                            int(round(koordinatlar[6][1])),
                            int(round(koordinatlar[6][2])),
                        )
                        govde_ust = (
                            int(round(koordinatlar[7][1])),
                            int(round(koordinatlar[7][2])),
                        )
                        bas_uc = (
                            int(round(koordinatlar[4][1])),
                            int(round(koordinatlar[4][2])),
                        )

                        _, oran, el_boyutu = isaret_govde_tik_orani(koordinatlar)

                        if gecis_bekleme_karesi > 0:
                            gecis_bekleme_karesi -= 1
                            onceki_x, onceki_y = fare.imlec_konumu()
                            if kontrol_tipi == "lazer_isaret":
                                lazer_isaret.guncelle(
                                    koordinatlar[5][1],
                                    koordinatlar[5][2],
                                    imlec_fx,
                                    imlec_fy,
                                    el_boyutu,
                                    gercek_genislik,
                                    gercek_yukseklik,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    dt=dt,
                                    hareket_izni=False,
                                    eklem6=(koordinatlar[6][1], koordinatlar[6][2]),
                                    eklem7=(koordinatlar[7][1], koordinatlar[7][2]),
                                )
                            elif kontrol_tipi == "gizli_ekran":
                                gizli_ekran.guncelle(
                                    imlec_fx,
                                    imlec_fy,
                                    gercek_genislik,
                                    gercek_yukseklik,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    dt=dt,
                                    hareket_izni=False,
                                )
                            elif kontrol_tipi == "kayan_ekran":
                                kayan_ekran.guncelle(
                                    imlec_fx,
                                    imlec_fy,
                                    onceki_x,
                                    onceki_y,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    dt=dt,
                                    hareket_izni=False,
                                    el_boyutu_px=el_boyutu,
                                )
                            else:
                                touchpad.guncelle(
                                    imlec_fx,
                                    imlec_fy,
                                    onceki_x,
                                    onceki_y,
                                    gercek_genislik,
                                    gercek_yukseklik,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    hareket_izni=False,
                                    el_boyutu_px=el_boyutu,
                                )
                        else:
                            yeni_basti = tiklama.guncelle(
                                oran,
                                ozel_birak_orani=(
                                    surukleme_birak_orani if tik_surukle.surukleme_aktif else None
                                ),
                            )

                            if onceki_x is None or onceki_y is None:
                                onceki_x, onceki_y = fare.imlec_konumu()

                            aday_x, aday_y = onceki_x, onceki_y
                            if yeni_basti:
                                # Baş parmak dokunurken oluşan parmak kaymasını geri al
                                aday_x, aday_y = hedef_koruma.kararli_hedef_bul(
                                    simdi, onceki_x, onceki_y
                                )

                            olay, olay_x, olay_y = tik_surukle.guncelle(
                                tiklama.basili, aday_x, aday_y, simdi
                            )
                            if olay == "sol_tik":
                                onceki_x, onceki_y = olay_x, olay_y
                                fare.tasi(olay_x, olay_y)
                                fare.sol_tik()
                                cubuk_kilidi_x = None
                                son_tik_etiketi = "SOL TIK!"
                                son_tik_bitis = simdi + 0.25
                            elif olay == "cift_tik":
                                onceki_x, onceki_y = olay_x, olay_y
                                fare.tasi(olay_x, olay_y)
                                fare.sol_birak()
                                fare.sol_tik()
                                cubuk_kilidi_x = None
                                son_tik_etiketi = "CIFT TIK!"
                                son_tik_bitis = simdi + 0.28
                            elif olay == "surukle_basla":
                                onceki_x, onceki_y = olay_x, olay_y
                                fare.tasi(olay_x, olay_y)
                                fare.sol_bas()
                                cubuk_kilidi_x = (
                                    olay_x
                                    if sag_kaydirma_cubugu_bolgesinde_mi(
                                        olay_x, ekran_genislik, cubuk_kilit_genisligi_px
                                    )
                                    else None
                                )
                            elif olay == "surukle_bitir":
                                fare.sol_birak()
                                cubuk_kilidi_x = None

                            surukleme_aktif = tik_surukle.surukleme_aktif

                            # Dokunuş anında ve tıklama sonrası kısa kilit boyunca hedefi koru
                            kisa_tik_kilidi = (not surukleme_aktif) and (
                                tik_surukle.kilit_aktif or tiklama.kilit_aktif
                            )
                            imlec_kilitli = kisa_tik_kilidi or (
                                (not surukleme_aktif)
                                and sabitleme_orani > 0.0
                                and tiklama.filtreli_oran < sabitleme_orani
                            )

                            # Baş parmak gövdeye yaklaşırken (0.36 -> 0.24) erken stabilizasyon
                            yaklasim_aralik = max(
                                tiklama_yaklasim_baslangic - tiklama_basla_orani, 0.05
                            )
                            tik_yaklasimi = (
                                max(
                                    0.0,
                                    min(
                                        1.0,
                                        (tiklama_yaklasim_baslangic - tiklama.filtreli_oran)
                                        / yaklasim_aralik,
                                    ),
                                )
                                if not surukleme_aktif
                                else 0.0
                            )

                            if kontrol_tipi == "lazer_isaret":
                                fare_x, fare_y = lazer_isaret.guncelle(
                                    koordinatlar[5][1],
                                    koordinatlar[5][2],
                                    imlec_fx,
                                    imlec_fy,
                                    el_boyutu,
                                    gercek_genislik,
                                    gercek_yukseklik,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    dt=dt,
                                    hareket_izni=not imlec_kilitli,
                                    tiklama_yaklasimi=tik_yaklasimi,
                                    eklem6=(koordinatlar[6][1], koordinatlar[6][2]),
                                    eklem7=(koordinatlar[7][1], koordinatlar[7][2]),
                                )
                                if surukleme_aktif and cubuk_kilidi_x is not None:
                                    fare_x = cubuk_kilidi_x
                                if not imlec_kilitli:
                                    onceki_x, onceki_y = fare_x, fare_y
                                    hedef_koruma.kaydet(
                                        simdi, fare_x, fare_y, tiklama.filtreli_oran
                                    )
                                    fare.tasi(fare_x, fare_y)
                                if cizim_goster:
                                    lx1, ly1, lx2, ly2 = lazer_isaret.aktif_alan_pikselleri(
                                        gercek_genislik, gercek_yukseklik
                                    )
                                    cv2.rectangle(kare, (lx1, ly1), (lx2, ly2), (255, 200, 0), 1)
                                    hedef_pt = lazer_isaret.son_isaret_noktasi
                                    if hedef_pt is not None:
                                        hx, hy = int(round(hedef_pt[0])), int(round(hedef_pt[1]))
                                        lazer_renk = (
                                            (0, 255, 140)
                                            if tik_yaklasimi >= 0.35
                                            else (0, 255, 255)
                                        )
                                        cv2.line(kare, (imlec_x, imlec_y), (hx, hy), lazer_renk, 1)
                                        cv2.circle(kare, (hx, hy), 6, lazer_renk, 2)
                            elif kontrol_tipi == "gizli_ekran":
                                fare_x, fare_y = gizli_ekran.guncelle(
                                    imlec_fx,
                                    imlec_fy,
                                    gercek_genislik,
                                    gercek_yukseklik,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    dt=dt,
                                    hareket_izni=not imlec_kilitli,
                                )
                                if surukleme_aktif and cubuk_kilidi_x is not None:
                                    fare_x = cubuk_kilidi_x
                                if not imlec_kilitli:
                                    onceki_x, onceki_y = fare_x, fare_y
                                    hedef_koruma.kaydet(
                                        simdi, fare_x, fare_y, tiklama.filtreli_oran
                                    )
                                    fare.tasi(fare_x, fare_y)
                                if cizim_goster:
                                    gx1, gy1, gx2, gy2 = gizli_ekran.aktif_alan_pikselleri(
                                        gercek_genislik, gercek_yukseklik
                                    )
                                    cv2.rectangle(kare, (gx1, gy1), (gx2, gy2), (255, 200, 0), 1)
                            elif kontrol_tipi == "kayan_ekran":
                                if onceki_x is None or onceki_y is None:
                                    onceki_x, onceki_y = fare.imlec_konumu()
                                # Tıklamaya yaklaşırken kilitlemeden hafifçe dengele
                                ekstra_yavaslatma = (
                                    0.65
                                    if (
                                        not surukleme_aktif
                                        and tiklama.filtreli_oran < tiklama_yavaslatma_orani
                                    )
                                    else 1.0
                                )
                                parmak_egimi = parmak_egimi_hesapla(koordinatlar)
                                fare_x, fare_y = kayan_ekran.guncelle(
                                    imlec_fx,
                                    imlec_fy,
                                    onceki_x,
                                    onceki_y,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    dt=dt,
                                    hareket_izni=not imlec_kilitli,
                                    el_boyutu_px=el_boyutu,
                                    ekstra_yavaslatma=ekstra_yavaslatma,
                                    parmak_egimi=parmak_egimi,
                                )
                                if surukleme_aktif and cubuk_kilidi_x is not None:
                                    fare_x = cubuk_kilidi_x
                                if not imlec_kilitli:
                                    onceki_x, onceki_y = fare_x, fare_y
                                    hedef_koruma.kaydet(
                                        simdi, fare_x, fare_y, tiklama.filtreli_oran
                                    )
                                    fare.tasi(fare_x, fare_y)
                                if cizim_goster:
                                    sinir = kayan_ekran.kutu_sinirlari()
                                    if sinir is not None:
                                        cv2.rectangle(
                                            kare,
                                            (int(sinir[0]), int(sinir[1])),
                                            (int(sinir[2]), int(sinir[3])),
                                            (255, 200, 0),
                                            1,
                                        )
                            elif kontrol_tipi == "goreli":
                                if onceki_x is None or onceki_y is None:
                                    onceki_x, onceki_y = fare.imlec_konumu()
                                parmak_egimi = parmak_egimi_hesapla(koordinatlar)
                                fare_x, fare_y, (itme_x, itme_y) = touchpad.guncelle(
                                    imlec_fx,
                                    imlec_fy,
                                    onceki_x,
                                    onceki_y,
                                    gercek_genislik,
                                    gercek_yukseklik,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    hareket_izni=not imlec_kilitli,
                                    el_boyutu_px=el_boyutu,
                                    parmak_egimi=parmak_egimi,
                                )
                                if not imlec_kilitli:
                                    onceki_x, onceki_y = fare_x, fare_y
                                    hedef_koruma.kaydet(
                                        simdi, fare_x, fare_y, tiklama.filtreli_oran
                                    )
                                    fare.tasi(fare_x, fare_y)
                                    _kenar_itme_gostergesi_ciz(kare, itme_x, itme_y)
                            elif not imlec_kilitli or onceki_x is None:
                                hedef_x, hedef_y = koordinat_esle(
                                    imlec_fx,
                                    imlec_fy,
                                    gercek_genislik,
                                    gercek_yukseklik,
                                    ekran_genislik,
                                    ekran_yukseklik,
                                    cerceve_payi_x=cerceve_payi_x,
                                    cerceve_payi_y=cerceve_payi_y,
                                )
                                fare_x, fare_y = imlec_yumusat(
                                    hedef_x,
                                    hedef_y,
                                    onceki_x,
                                    onceki_y,
                                    min_alpha=min_alpha,
                                    max_alpha=max_alpha,
                                    hiz_esigi_px=hiz_esigi_px,
                                    olu_bolge_px=olu_bolge_px,
                                )
                                onceki_x, onceki_y = fare_x, fare_y
                                hedef_koruma.kaydet(simdi, fare_x, fare_y, tiklama.filtreli_oran)
                                fare.tasi(fare_x, fare_y)

                            if cizim_goster:
                                tik_gorunur = tiklama.basili or simdi < son_tik_bitis
                                if surukleme_aktif:
                                    imlec_rengi = (0, 140, 255)
                                    aktif_etiket = (
                                        "CUBUK TASI" if cubuk_kilidi_x is not None else "TASIYOR"
                                    )
                                    aktif_renk = (0, 140, 255)
                                elif tik_gorunur:
                                    imlec_rengi = (0, 255, 0)
                                    aktif_etiket = son_tik_etiketi
                                    aktif_renk = (0, 255, 0)
                                elif tik_yaklasimi >= 0.35 or imlec_kilitli:
                                    imlec_rengi = (0, 255, 180)
                                    aktif_etiket = "HEDEF KILIT"
                                    aktif_renk = (0, 255, 180)
                                    cv2.circle(kare, (imlec_x, imlec_y), 15, (0, 255, 180), 2)
                                elif (
                                    kontrol_tipi == "kayan_ekran" and kayan_ekran.nisan_aktif
                                ) or (kontrol_tipi == "lazer_isaret" and lazer_isaret.nisan_aktif):
                                    imlec_rengi = (255, 255, 0)
                                    aktif_etiket = "NISAN"
                                    aktif_renk = (255, 255, 0)
                                    cv2.circle(kare, (imlec_x, imlec_y), 16, (255, 255, 0), 1)
                                else:
                                    imlec_rengi = (255, 180, 0)

                                cv2.circle(
                                    kare,
                                    (imlec_x, imlec_y),
                                    13 if (tik_gorunur or surukleme_aktif) else 9,
                                    imlec_rengi,
                                    cv2.FILLED,
                                )
                                tik_rengi = (
                                    (0, 140, 255)
                                    if surukleme_aktif
                                    else ((0, 255, 0) if tik_gorunur else (255, 0, 255))
                                )
                                cv2.line(kare, govde_alt, govde_ust, tik_rengi, 4)
                                cv2.circle(kare, bas_uc, 7, tik_rengi, cv2.FILLED)
                                cv2.putText(
                                    kare,
                                    f"Govde: {tiklama.filtreli_oran:.2f}",
                                    (gercek_genislik - 155, 28),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.55,
                                    tik_rengi,
                                    2,
                                    cv2.LINE_AA,
                                )
                                if sistem_komut_yoneticisi is not None:
                                    if sistem_komutlar_aktif:
                                        jest_metni = (
                                            f"Jest: {sistem_komut_yoneticisi.son_jest or '-'}"
                                        )
                                        jest_renk = (255, 220, 0)
                                    else:
                                        jest_metni = "Jest: KAPALI"
                                        jest_renk = (160, 160, 160)
                                    cv2.putText(
                                        kare,
                                        jest_metni,
                                        (gercek_genislik - 155, 52),
                                        cv2.FONT_HERSHEY_SIMPLEX,
                                        0.5,
                                        jest_renk,
                                        1,
                                        cv2.LINE_AA,
                                    )
                else:
                    kayip_kare_sayaci += 1
                    if kayip_kare_sayaci >= el_kayip_toleransi:
                        fare.sol_birak()
                        onceki_x, onceki_y = None, None
                        hedef_koruma.sifirla()
                        durum_filtresi.sifirla("duraklat")
                        gizli_ekran.sifirla()
                        lazer_isaret.sifirla()
                        kayan_ekran.sifirla()
                        touchpad.sifirla()
                        kaydirma_motoru.sifirla()
                        tiklama.sifirla()
                        tik_surukle.sifirla()
                        if sistem_komut_yoneticisi is not None:
                            sistem_komut_yoneticisi.sifirla()

            if cizim_goster:
                if not duraklatildi:
                    bulucu.elleri_ciz(kare)
                _komut_rehberi_ciz(
                    kare,
                    imlec_durdurma_kodu,
                    kaydirma_kodu,
                    sistem_komutlar_mevcut=sistem_komut_yoneticisi is not None,
                    sistem_komutlar_aktif=sistem_komutlar_aktif,
                )

            if simdi < son_acilan_bitis and son_acilan_metin:
                cv2.putText(
                    kare,
                    son_acilan_metin,
                    (10, 58),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 140),
                    2,
                    cv2.LINE_AA,
                )

            anlik_fps = 1.0 / max(simdi - onceki_zaman, 1e-6)
            fps_yumusak = fps_yumusak * 0.85 + min(anlik_fps, float(hedef_fps)) * 0.15
            onceki_zaman = simdi

            durum_metni = (
                "DURAKLATILDI" if duraklatildi else f"{aktif_etiket} | FPS: {int(fps_yumusak)}"
            )
            durum_rengi = (0, 165, 255) if duraklatildi else aktif_renk
            cv2.putText(
                kare,
                durum_metni,
                (10, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                durum_rengi,
                2,
                cv2.LINE_AA,
            )

            cv2.imshow("Proje: El Takibi", kare)

            tus = cv2.waitKey(1) & 0xFF
            if tus == ord("q"):
                break
            if tus == ord("p"):
                duraklatildi = not duraklatildi
                fare.sol_birak()
                onceki_x, onceki_y = None, None
                hedef_koruma.sifirla()
                durum_filtresi.sifirla("duraklat")
                gizli_ekran.sifirla()
                lazer_isaret.sifirla()
                kayan_ekran.sifirla()
                touchpad.sifirla()
                kaydirma_motoru.sifirla()
                tiklama.sifirla()
                tik_surukle.sifirla()
                if sistem_komut_yoneticisi is not None:
                    sistem_komut_yoneticisi.sifirla()
            if tus == ord("c") and sistem_komut_yoneticisi is not None:
                sistem_komutlar_aktif = not sistem_komutlar_aktif
                sistem_komut_yoneticisi.sifirla()
                son_acilan_metin = (
                    "JEST KOMUTLARI: ACIK" if sistem_komutlar_aktif else "JEST KOMUTLARI: KAPALI"
                )
                son_acilan_bitis = simdi + 1.5
            if tus == ord("d"):
                cizim_goster = not cizim_goster
    finally:
        fare.sol_birak()
        yakalayici.kapat()
        bulucu.kapat()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
