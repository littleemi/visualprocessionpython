from __future__ import annotations

import sys
import time
from pathlib import Path

import cv2

# Doğrudan `python src/kamera.py` ile çalıştırıldığında da `src.*` importlarının çalışmasını sağlar
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.el_takibi import ElBulucu
from src.fare_kontrol import (
    SistemFaresi,
    TiklamaDurumMakinesi,
    ayar_yukle,
    imlec_yumusat,
    kistirma_orani_hesapla,
    koordinat_esle,
)
from src.komutlar.komut_yoneticisi import KomutYoneticisi, komut_ayari_yukle
from src.komutlar.komut_yurutucu import macos_erisilebilirlik_izni_var_mi


def _kamera_ac(cihaz_indeksi: int, genislik: int, yukseklik: int) -> cv2.VideoCapture:
    """Windows'ta düşük gecikme için DirectShow (CAP_DSHOW) dener, gerekirse varsayılana düşer."""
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
    kamera.set(cv2.CAP_PROP_FRAME_WIDTH, genislik)
    kamera.set(cv2.CAP_PROP_FRAME_HEIGHT, yukseklik)
    return kamera


def main() -> None:
    ayarlar = ayar_yukle()
    kamera_ayari = ayarlar["kamera"]
    el_ayari = ayarlar["el_takibi"]
    fare_ayari = ayarlar["fare_kontrol"]

    kamera = _kamera_ac(
        int(kamera_ayari["cihaz_indeksi"]),
        int(kamera_ayari["genislik"]),
        int(kamera_ayari["yukseklik"]),
    )

    bulucu = ElBulucu(
        max_el_sayisi=int(el_ayari["max_el_sayisi"]),
        model_karmasikligi=int(el_ayari["model_karmasikligi"]),
        min_tespit_guveni=float(el_ayari["min_tespit_guveni"]),
        min_takip_guveni=float(el_ayari["min_takip_guveni"]),
    )

    fare = SistemFaresi(failsafe=bool(fare_ayari["failsafe"]))
    ekran_genislik, ekran_yukseklik = fare.ekran_boyutu()

    imlec_noktasi = int(fare_ayari["imlec_noktasi"])
    cerceve_payi_x = int(fare_ayari["cerceve_payi_x"])
    cerceve_payi_y = int(fare_ayari["cerceve_payi_y"])
    min_alpha = float(fare_ayari["min_yumusatma"])
    max_alpha = float(fare_ayari["max_yumusatma"])
    hiz_esigi_px = float(fare_ayari["hiz_esigi_px"])
    olu_bolge_px = float(fare_ayari["olu_bolge_px"])
    sabitleme_orani = float(fare_ayari["tiklama_sabitleme_orani"])
    el_kayip_toleransi = int(fare_ayari["el_kayip_tolerans_karesi"])
    cizim_goster = bool(kamera_ayari["cizim_goster"])

    tiklama = TiklamaDurumMakinesi(
        basla_orani=float(fare_ayari["tiklama_basla_orani"]),
        birak_orani=float(fare_ayari["tiklama_birak_orani"]),
        onay_karesi=int(fare_ayari["tiklama_onay_karesi"]),
    )

    komut_ayari = komut_ayari_yukle()
    komut_yoneticisi = KomutYoneticisi(ayarlar=komut_ayari)
    komutlar_aktif = bool(komut_ayari["genel"].get("aktif", True))

    onceki_x: float | None = None
    onceki_y: float | None = None
    kayip_kare_sayaci = 0
    duraklatildi = False
    onceki_zaman = time.perf_counter()

    print("Fare ve el komutu kontrolü devrede!")
    if not macos_erisilebilirlik_izni_var_mi():
        print(
            "[UYARI] macOS Erişilebilirlik izni kapalı! Tıklama ve klavye kısayolları çalışmaz.\n"
            "        Sistem Ayarları -> Gizlilik ve Güvenlik -> Erişilebilirlik altından Terminali açın."
        )
    print("İmleç: Avuç merkezi | Sol Tık: Baş+İşaret | Sağ Tık: Baş+Orta")
    print("Sabit Jestler -> Yumruk: Oynat/Duraklat | Başparmak Yukarı/Aşağı: Ses | Boynuz: Ekran Görüntüsü")
    print("Hareket -> 2 Parmak Dikey: Akıcı Sayfa Kaydır")
    print("Kısayollar -> Duraklat: 'p' | Komutlar: 'c' | Çizim: 'd' | Çıkış: 'q'")

    try:
        while True:
            basarili_mi, kare = kamera.read()
            if not basarili_mi:
                break

            kare = cv2.flip(kare, 1)
            gercek_yukseklik, gercek_genislik, _ = kare.shape

            cv2.rectangle(
                kare,
                (cerceve_payi_x, cerceve_payi_y),
                (gercek_genislik - cerceve_payi_x, gercek_yukseklik - cerceve_payi_y),
                (255, 200, 0),
                2,
            )

            if not duraklatildi:
                kare = bulucu.elleri_bul(kare, cizim_yap=cizim_goster)
                koordinatlar = bulucu.pozisyon_bul(kare)

                if len(koordinatlar) > max(imlec_noktasi, 9):
                    kayip_kare_sayaci = 0
                    imlec_x, imlec_y = (
                        koordinatlar[imlec_noktasi][1],
                        koordinatlar[imlec_noktasi][2],
                    )
                    x1, y1 = koordinatlar[8][1], koordinatlar[8][2]  # İşaret parmağı
                    x2, y2 = koordinatlar[4][1], koordinatlar[4][2]  # Baş parmak

                    _, oran = kistirma_orani_hesapla(koordinatlar)
                    tiklandi = tiklama.guncelle(oran)

                    simdi_mono = time.monotonic()
                    if komutlar_aktif and not tiklama.basili and oran >= sabitleme_orani:
                        komut_yoneticisi.isle(koordinatlar, simdi=simdi_mono)
                    else:
                        komut_yoneticisi.sifirla()

                    # Kıstırma yaklaşırken veya komut pozu yapılırken imleci sabitle
                    imlec_kilitli = (
                        oran < sabitleme_orani
                        or tiklama.basili
                        or (komutlar_aktif and komut_yoneticisi.imlec_kilitli_mi)
                    )

                    if not imlec_kilitli or onceki_x is None:
                        hedef_x, hedef_y = koordinat_esle(
                            imlec_x,
                            imlec_y,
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
                        fare.tasi(fare_x, fare_y)

                    if tiklandi:
                        fare.sol_tik()

                    if cizim_goster:
                        imlec_rengi = (0, 255, 255) if imlec_kilitli else (255, 180, 0)
                        cv2.circle(kare, (imlec_x, imlec_y), 9, imlec_rengi, cv2.FILLED)

                        tik_rengi = (0, 255, 0) if tiklama.basili else (255, 0, 255)
                        cv2.circle(kare, (x1, y1), 7, tik_rengi, cv2.FILLED)
                        cv2.circle(kare, (x2, y2), 7, tik_rengi, cv2.FILLED)
                        cv2.line(kare, (x1, y1), (x2, y2), tik_rengi, 2)

                        cv2.putText(
                            kare,
                            f"Oran: {oran:.2f} {'[TIK]' if tiklama.basili else ''}",
                            (10, 58),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            tik_rengi,
                            2,
                        )

                        if komutlar_aktif:
                            jest_etiket = komut_yoneticisi.son_jest or "-"
                            cv2.putText(
                                kare,
                                f"Jest: {jest_etiket}",
                                (10, 84),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.6,
                                (255, 220, 0),
                                2,
                            )
                            if (
                                komut_yoneticisi.son_komut
                                and (simdi_mono - komut_yoneticisi.son_komut_zamani) < 1.5
                            ):
                                cv2.putText(
                                    kare,
                                    f"Komut: {komut_yoneticisi.son_komut}",
                                    (10, 110),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.65,
                                    (0, 255, 120),
                                    2,
                                )
                        else:
                            cv2.putText(
                                kare,
                                "Komutlar: KAPALI",
                                (10, 84),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.6,
                                (0, 140, 255),
                                2,
                            )
                else:
                    kayip_kare_sayaci += 1
                    if kayip_kare_sayaci >= el_kayip_toleransi:
                        onceki_x, onceki_y = None, None
                        tiklama.sifirla()
                        komut_yoneticisi.sifirla()

            simdi = time.perf_counter()
            fps = 1.0 / max(simdi - onceki_zaman, 1e-6)
            onceki_zaman = simdi

            durum_metni = "DURAKLATILDI" if duraklatildi else f"FPS: {int(fps)}"
            durum_rengi = (0, 165, 255) if duraklatildi else (0, 255, 0)
            cv2.putText(
                kare,
                durum_metni,
                (10, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.75,
                durum_rengi,
                2,
            )

            cv2.imshow("Proje: El Takibi", kare)

            tus = cv2.waitKey(1) & 0xFF
            if tus == ord("q"):
                break
            if tus == ord("p"):
                duraklatildi = not duraklatildi
                onceki_x, onceki_y = None, None
                tiklama.sifirla()
                komut_yoneticisi.sifirla()
            if tus == ord("c"):
                komutlar_aktif = not komutlar_aktif
                komut_yoneticisi.sifirla()
            if tus == ord("d"):
                cizim_goster = not cizim_goster
    finally:
        kamera.release()
        bulucu.kapat()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
