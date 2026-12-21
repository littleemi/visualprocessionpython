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
    goreli_imlec_guncelle,
    imlec_yumusat,
    kistirma_orani_hesapla,
    koordinat_esle,
)
from src.komutlar import (
    HAREKET_ADLARI,
    KomutYoneticisi,
    komutu_calistir,
    parmak_durumlari_bul,
)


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


def _komut_rehberi_ciz(kare, eslesmeler: dict, mod_gecis_kodu: str) -> None:
    """Komut modunda sol alt köşeye tanımlı hareket -> uygulama rehberini çizer."""
    yukseklik = kare.shape[0]
    satirlar = [
        f"{HAREKET_ADLARI.get(kod, kod)} -> {bilgi.get('ad', kod)}"
        for kod, bilgi in eslesmeler.items()
    ]
    satirlar.append(f"{HAREKET_ADLARI.get(mod_gecis_kodu, mod_gecis_kodu)} (1.2sn) -> Fare Modu")
    baslangic_y = max(90, yukseklik - 20 * len(satirlar) - 16)
    for i, satir in enumerate(satirlar):
        cv2.putText(
            kare,
            satir,
            (10, baslangic_y + i * 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (230, 230, 230),
            1,
            cv2.LINE_AA,
        )


def _ilerleme_cubugu_ciz(kare, metin: str, ilerleme: float) -> None:
    """Ekrana dolan komut onay çubuğu çizer."""
    h, w, _ = kare.shape
    bar_w = min(360, w - 40)
    x0 = (w - bar_w) // 2
    y0 = h - 42
    dolu_w = int(bar_w * max(0.0, min(1.0, ilerleme)))

    cv2.rectangle(kare, (x0, y0), (x0 + bar_w, y0 + 20), (50, 50, 50), cv2.FILLED)
    cv2.rectangle(kare, (x0, y0), (x0 + dolu_w, y0 + 20), (0, 220, 100), cv2.FILLED)
    cv2.rectangle(kare, (x0, y0), (x0 + bar_w, y0 + 20), (255, 255, 255), 1)
    cv2.putText(
        kare,
        f"{metin} %{int(ilerleme * 100)}",
        (x0, y0 - 8),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 140),
        2,
        cv2.LINE_AA,
    )


def main() -> None:
    ayarlar = ayar_yukle()
    kamera_ayari = ayarlar["kamera"]
    el_ayari = ayarlar["el_takibi"]
    fare_ayari = ayarlar["fare_kontrol"]
    komut_ayari = ayarlar["komutlar"]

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

    kontrol_tipi = str(fare_ayari.get("kontrol_tipi", "goreli")).lower()
    imlec_noktasi = int(fare_ayari["imlec_noktasi"])
    cerceve_payi_x = int(fare_ayari["cerceve_payi_x"])
    cerceve_payi_y = int(fare_ayari["cerceve_payi_y"])
    min_alpha = float(fare_ayari["min_yumusatma"])
    max_alpha = float(fare_ayari["max_yumusatma"])
    hiz_esigi_px = float(fare_ayari["hiz_esigi_px"])
    olu_bolge_px = float(fare_ayari["olu_bolge_px"])
    hassasiyet_yavas = float(fare_ayari.get("goreli_hassasiyet_yavas", 1.8))
    hassasiyet_hizli = float(fare_ayari.get("goreli_hassasiyet_hizli", 3.8))
    goreli_hiz_esigi_px = float(fare_ayari.get("goreli_hiz_esigi_px", 18.0))
    sabitleme_orani = float(fare_ayari["tiklama_sabitleme_orani"])
    el_kayip_toleransi = int(fare_ayari["el_kayip_tolerans_karesi"])
    cizim_goster = bool(kamera_ayari["cizim_goster"])

    mod = str(kamera_ayari.get("baslangic_modu", "komut")).lower()
    if mod not in {"komut", "fare"}:
        mod = "komut"

    tiklama = TiklamaDurumMakinesi(
        basla_orani=float(fare_ayari["tiklama_basla_orani"]),
        birak_orani=float(fare_ayari["tiklama_birak_orani"]),
        onay_karesi=int(fare_ayari["tiklama_onay_karesi"]),
    )
    komut_yoneticisi = KomutYoneticisi(
        eslesmeler=dict(komut_ayari.get("eslesmeler", {})),
        tutma_suresi_sn=float(komut_ayari.get("tutma_suresi_sn", 0.9)),
        bekleme_suresi_sn=float(komut_ayari.get("bekleme_suresi_sn", 3.0)),
    )
    mod_gecis_kodu = str(komut_ayari.get("mod_gecis_kodu", "00000"))
    mod_tetikleyici = KomutYoneticisi(
        eslesmeler={mod_gecis_kodu: {"ad": "Mod Degistir"}},
        tutma_suresi_sn=float(komut_ayari.get("mod_gecis_suresi_sn", 1.2)),
        bekleme_suresi_sn=2.0,
    )

    onceki_x: float | None = None
    onceki_y: float | None = None
    onceki_el_x: float | None = None
    onceki_el_y: float | None = None
    kayip_kare_sayaci = 0
    duraklatildi = False
    onceki_zaman = time.perf_counter()

    print("El Kontrol Sistemi devrede!")
    print("Kisayollar -> Mod degistir (Komut/Fare): 'm' | Duraklat: 'p' | Cizim: 'd' | Cikis: 'q'")

    try:
        while True:
            basarili_mi, kare = kamera.read()
            if not basarili_mi:
                break

            kare = cv2.flip(kare, 1)
            gercek_yukseklik, gercek_genislik, _ = kare.shape
            simdi = time.perf_counter()

            if mod == "fare" and kontrol_tipi == "mutlak":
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
                parmak_kodu = parmak_durumlari_bul(koordinatlar) if len(koordinatlar) >= 21 else ""

                # Her iki modda da yumruk (mod_gecis_kodu) sabit tutulursa mod değiştir
                mod_gecis_aktif = False
                if parmak_kodu:
                    mod_durumu = mod_tetikleyici.guncelle(parmak_kodu, simdi)
                    if mod_durumu.tetiklendi:
                        mod = "fare" if mod == "komut" else "komut"
                        onceki_x, onceki_y = None, None
                        onceki_el_x, onceki_el_y = None, None
                        tiklama.sifirla()
                        komut_yoneticisi.sifirla()
                        print(f"[MOD] Yeni mod: {mod.upper()}")
                        mod_gecis_aktif = True
                    elif mod_durumu.komut_adi and not mod_durumu.beklemede:
                        hedef_mod_metni = (
                            "FARE MODUNA GECILIYOR..."
                            if mod == "komut"
                            else "KOMUT MODUNA GECILIYOR..."
                        )
                        _ilerleme_cubugu_ciz(kare, hedef_mod_metni, mod_durumu.ilerleme)
                        mod_gecis_aktif = True
                else:
                    mod_tetikleyici.sifirla()

                if mod == "komut":
                    _komut_rehberi_ciz(kare, komut_yoneticisi.eslesmeler, mod_gecis_kodu)
                    if parmak_kodu and not mod_gecis_aktif:
                        durum = komut_yoneticisi.guncelle(parmak_kodu, simdi)

                        if durum.tetiklendi and durum.hedef_komut is not None:
                            komutu_calistir(durum.hedef_komut)
                            print(f"[KOMUT] Acildi: {durum.komut_adi}")

                        if durum.beklemede:
                            cv2.putText(
                                kare,
                                f"ACILDI: {durum.komut_adi}",
                                (10, 62),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.7,
                                (0, 255, 140),
                                2,
                                cv2.LINE_AA,
                            )
                        elif durum.komut_adi:
                            _ilerleme_cubugu_ciz(
                                kare, f"{durum.komut_adi} aciliyor...", durum.ilerleme
                            )
                        elif durum.hareket_adi:
                            cv2.putText(
                                kare,
                                f"Hareket: {durum.hareket_adi}",
                                (10, 62),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.6,
                                (200, 220, 255),
                                2,
                                cv2.LINE_AA,
                            )
                    elif not parmak_kodu:
                        komut_yoneticisi.sifirla()

                elif len(koordinatlar) > max(imlec_noktasi, 9) and not mod_gecis_aktif:
                    kayip_kare_sayaci = 0
                    imlec_x, imlec_y = (
                        koordinatlar[imlec_noktasi][1],
                        koordinatlar[imlec_noktasi][2],
                    )
                    x1, y1 = koordinatlar[8][1], koordinatlar[8][2]
                    x2, y2 = koordinatlar[4][1], koordinatlar[4][2]

                    _, oran = kistirma_orani_hesapla(koordinatlar)
                    tiklandi = tiklama.guncelle(oran)

                    imlec_kilitli = oran < sabitleme_orani or tiklama.basili

                    if kontrol_tipi == "goreli":
                        if onceki_x is None or onceki_y is None:
                            onceki_x, onceki_y = fare.imlec_konumu()
                        if not imlec_kilitli:
                            fare_x, fare_y = goreli_imlec_guncelle(
                                imlec_x,
                                imlec_y,
                                onceki_el_x,
                                onceki_el_y,
                                onceki_x,
                                onceki_y,
                                ekran_genislik,
                                ekran_yukseklik,
                                hassasiyet_yavas=hassasiyet_yavas,
                                hassasiyet_hizli=hassasiyet_hizli,
                                hiz_esigi_px=goreli_hiz_esigi_px,
                                olu_bolge_px=olu_bolge_px,
                            )
                            onceki_x, onceki_y = fare_x, fare_y
                            fare.tasi(fare_x, fare_y)
                        onceki_el_x, onceki_el_y = float(imlec_x), float(imlec_y)
                    elif not imlec_kilitli or onceki_x is None:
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
                            (10, 62),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            tik_rengi,
                            2,
                        )
                else:
                    kayip_kare_sayaci += 1
                    if kayip_kare_sayaci >= el_kayip_toleransi:
                        onceki_x, onceki_y = None, None
                        onceki_el_x, onceki_el_y = None, None
                        tiklama.sifirla()

            fps = 1.0 / max(simdi - onceki_zaman, 1e-6)
            onceki_zaman = simdi

            mod_etiketi = "KOMUT MODU" if mod == "komut" else "FARE MODU"
            durum_metni = (
                "DURAKLATILDI" if duraklatildi else f"{mod_etiketi} | FPS: {int(fps)} | m:Mod"
            )
            durum_rengi = (
                (0, 165, 255)
                if duraklatildi
                else ((0, 255, 180) if mod == "komut" else (0, 255, 0))
            )
            cv2.putText(
                kare,
                durum_metni,
                (10, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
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
                onceki_x, onceki_y = None, None
                onceki_el_x, onceki_el_y = None, None
                tiklama.sifirla()
                komut_yoneticisi.sifirla()
                mod_tetikleyici.sifirla()
            if tus == ord("d"):
                cizim_goster = not cizim_goster
            if tus == ord("m"):
                mod = "fare" if mod == "komut" else "komut"
                onceki_x, onceki_y = None, None
                onceki_el_x, onceki_el_y = None, None
                tiklama.sifirla()
                komut_yoneticisi.sifirla()
                mod_tetikleyici.sifirla()
    finally:
        kamera.release()
        bulucu.kapat()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
