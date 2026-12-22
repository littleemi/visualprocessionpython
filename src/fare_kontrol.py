from __future__ import annotations

import contextlib
import copy
import ctypes
import json
import math
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

VARSAYILAN_AYARLAR: dict[str, Any] = {
    "kamera": {
        "cihaz_indeksi": 0,
        "genislik": 640,
        "yukseklik": 360,
        "hedef_fps": 60,
        "islem_genislik": 416,
        "cizim_goster": True,
    },
    "el_takibi": {
        "max_el_sayisi": 1,
        "model_karmasikligi": 0,
        "min_tespit_guveni": 0.65,
        "min_takip_guveni": 0.65,
    },
    "fare_kontrol": {
        "kontrol_tipi": "lazer_isaret",
        "imlec_noktasi": 8,
        "ekran_sol_pay": 0.24,
        "ekran_sag_pay": 0.24,
        "ekran_ust_pay": 0.25,
        "ekran_alt_pay": 0.25,
        "lazer_uzatma_x": 2.6,
        "lazer_uzatma_y": 3.0,
        "lazer_dikey_ofset_orani": 0.34,
        "lazer_kose_guclendirme": 0.25,
        "lazer_kose_stabilizasyon": 0.45,
        "lazer_on_filtre_cutoff": 0.0,
        "lazer_on_filtre_beta": 0.0,
        "lazer_nisan_hiz_px_sn": 180.0,
        "lazer_nisan_cikis_px_sn": 320.0,
        "lazer_nisan_carpan": 0.55,
        "lazer_ongoru_sn": 0.0,
        "lazer_titreme_yaricap_px": 4.5,
        "lazer_yumusak_gecis_px": 14.0,
        "cerceve_payi_x": 60,
        "cerceve_payi_y": 40,
        "kutu_genislik_orani": 1.12,
        "kutu_yukseklik_orani": 0.68,
        "kutu_overscan": 0.08,
        "filtre_min_cutoff": 0.85,
        "filtre_beta": 4.2,
        "ekran_olu_bolge_px": 2.0,
        "nisan_hiz_esigi_px_sn": 160.0,
        "nisan_cikis_hiz_px_sn": 340.0,
        "nisan_carpan": 0.6,
        "ust_cubuk_yukseklik_px": 64,
        "ust_cubuk_nisan_carpan": 0.52,
        "tiklama_yavaslatma_orani": 0.3,
        "tamamlama_hizi_px": 0.0,
        "min_yumusatma": 0.18,
        "max_yumusatma": 0.6,
        "hiz_esigi_px": 80.0,
        "olu_bolge_px": 0.35,
        "durma_esigi_px": 0.45,
        "el_filtre_min_alpha": 0.4,
        "el_filtre_max_alpha": 0.9,
        "goreli_hassasiyet_yavas": 1.4,
        "goreli_hassasiyet_hizli": 24.0,
        "goreli_hiz_esigi_px": 9.5,
        "dikey_carpan": 1.2,
        "referans_el_boyutu_px": 90.0,
        "kenar_bolge_x": 0.16,
        "kenar_bolge_y": 0.22,
        "kenar_itme_hizi_px": 32.0,
        "egim_esik_x": 0.48,
        "egim_esik_y_asagi": 0.18,
        "egim_itme_hizi_px": 34.0,
        "tiklama_basla_orani": 0.24,
        "tiklama_birak_orani": 0.265,
        "surukleme_birak_orani": 0.31,
        "surukleme_baslama_sn": 0.55,
        "tiklama_sabitleme_orani": 0.0,
        "tiklama_onay_karesi": 1,
        "tiklama_oran_filtre_alpha": 0.9,
        "tiklama_sonrasi_kilit_karesi": 3,
        "tiklama_yaklasim_baslangic": 0.36,
        "tiklama_hedef_guvenli_oran": 0.32,
        "tiklama_hedef_pencere_sn": 0.18,
        "cift_tik_penceresi_sn": 0.65,
        "cift_tik_yaricap_px": 70.0,
        "uc_tik_penceresi_sn": 0.75,
        "cubuk_kilit_genisligi_px": 36,
        "kaydirma_hassasiyet": 10.5,
        "kaydirma_olu_bolge_px": 1.0,
        "durum_kararlilik_karesi": 4,
        "el_kayip_tolerans_karesi": 6,
        "failsafe": True,
    },
    "komutlar": {
        "aktif": False,
        "tutma_suresi_sn": 0.65,
        "bekleme_suresi_sn": 2.5,
        "imlec_durdurma_kodu": "11111",
        "kaydirma_kodu": "01111",
        "eslesmeler": {},
    },
}


def ayar_yukle(yol: Path | str | None = None) -> dict[str, Any]:
    """JSON yapılandırma dosyasını okur ve eksik alanları varsayılanlarla tamamlar."""
    ayarlar = copy.deepcopy(VARSAYILAN_AYARLAR)
    if yol is None:
        yol = Path(__file__).resolve().parent.parent / "configs" / "ayarlar.json"
    else:
        yol = Path(yol)

    if not yol.exists():
        return ayarlar

    icerik = yol.read_text(encoding="utf-8").strip()
    if not icerik:
        return ayarlar

    kullanici_ayarlari = json.loads(icerik)
    for bolum, degerler in kullanici_ayarlari.items():
        if bolum in ayarlar and isinstance(degerler, dict):
            ayarlar[bolum].update(degerler)
        else:
            ayarlar[bolum] = degerler
    return ayarlar


def koordinat_esle(
    x: float,
    y: float,
    kamera_genislik: int,
    kamera_yukseklik: int,
    ekran_genislik: int,
    ekran_yukseklik: int,
    cerceve_payi_x: int = 120,
    cerceve_payi_y: int = 80,
) -> tuple[float, float]:
    """Kamera içindeki aktif çerçeve koordinatlarını ekran çözünürlüğüne oranlar."""
    sol_sinir = max(0, min(cerceve_payi_x, kamera_genislik // 2 - 1))
    sag_sinir = kamera_genislik - sol_sinir
    ust_sinir = max(0, min(cerceve_payi_y, kamera_yukseklik // 2 - 1))
    alt_sinir = kamera_yukseklik - ust_sinir

    kirpilmis_x = float(np.clip(x, sol_sinir, sag_sinir))
    kirpilmis_y = float(np.clip(y, ust_sinir, alt_sinir))

    fare_x = float(np.interp(kirpilmis_x, [sol_sinir, sag_sinir], [0, ekran_genislik - 1]))
    fare_y = float(np.interp(kirpilmis_y, [ust_sinir, alt_sinir], [0, ekran_yukseklik - 1]))
    return fare_x, fare_y


def imlec_yumusat(
    hedef_x: float,
    hedef_y: float,
    onceki_x: float | None,
    onceki_y: float | None,
    min_alpha: float = 0.15,
    max_alpha: float = 0.65,
    hiz_esigi_px: float = 80.0,
    olu_bolge_px: float = 3.0,
) -> tuple[float, float]:
    """Ölü bölge ve hıza duyarlı uyarlanabilir EMA ile titremesiz imleç hareketi üretir."""
    if not (0.0 < min_alpha <= max_alpha <= 1.0):
        raise ValueError("0 < min_alpha <= max_alpha <= 1 olmalıdır.")

    if onceki_x is None or onceki_y is None:
        return float(hedef_x), float(hedef_y)

    mesafe = math.hypot(hedef_x - onceki_x, hedef_y - onceki_y)
    if mesafe < olu_bolge_px:
        return float(onceki_x), float(onceki_y)

    # Yavaş hareketlerde hassas (min_alpha), hızlı hareketlerde tepkisel (max_alpha)
    oran = min(1.0, mesafe / max(hiz_esigi_px, 1e-6))
    alpha = min_alpha + (max_alpha - min_alpha) * oran

    yeni_x = onceki_x + alpha * (hedef_x - onceki_x)
    yeni_y = onceki_y + alpha * (hedef_y - onceki_y)
    return float(yeni_x), float(yeni_y)


def noktalar_arasi_mesafe(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    """İki 2B nokta arasındaki Öklid mesafesini hesaplar."""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def nokta_segment_mesafesi(
    nokta: tuple[float, float],
    baslangic: tuple[float, float],
    bitis: tuple[float, float],
) -> float:
    """Bir 2B noktanın [baslangic, bitis] doğru parçasına olan en kısa mesafesini hesaplar."""
    sx = bitis[0] - baslangic[0]
    sy = bitis[1] - baslangic[1]
    uzunluk_kare = sx * sx + sy * sy
    if uzunluk_kare <= 1e-9:
        return noktalar_arasi_mesafe(nokta, baslangic)
    t = ((nokta[0] - baslangic[0]) * sx + (nokta[1] - baslangic[1]) * sy) / uzunluk_kare
    t = max(0.0, min(1.0, t))
    en_yakin = (baslangic[0] + t * sx, baslangic[1] + t * sy)
    return noktalar_arasi_mesafe(nokta, en_yakin)


def goreli_imlec_guncelle(
    el_x: float,
    el_y: float,
    onceki_el_x: float | None,
    onceki_el_y: float | None,
    mevcut_fare_x: float,
    mevcut_fare_y: float,
    ekran_genislik: int,
    ekran_yukseklik: int,
    hassasiyet_yavas: float = 3.2,
    hassasiyet_hizli: float = 7.5,
    hiz_esigi_px: float = 14.0,
    olu_bolge_px: float = 1.5,
) -> tuple[float, float]:
    """Touchpad (göreli) modu: el hareketine göre imleci çerçeve sınırı olmadan kaydırır."""
    if onceki_el_x is None or onceki_el_y is None:
        return float(mevcut_fare_x), float(mevcut_fare_y)

    dx = el_x - onceki_el_x
    dy = el_y - onceki_el_y
    adim = math.hypot(dx, dy)
    if adim < olu_bolge_px:
        return float(mevcut_fare_x), float(mevcut_fare_y)

    oran = min(1.0, adim / max(hiz_esigi_px, 1e-6))
    hassasiyet = hassasiyet_yavas + (hassasiyet_hizli - hassasiyet_yavas) * oran

    yeni_x = float(np.clip(mevcut_fare_x + dx * hassasiyet, 0, ekran_genislik - 1))
    yeni_y = float(np.clip(mevcut_fare_y + dy * hassasiyet, 0, ekran_yukseklik - 1))
    return yeni_x, yeni_y


def parmak_egimi_hesapla(
    koordinatlar: Sequence[Sequence[int | float]],
) -> tuple[float, float]:
    """İşaret parmağı kökü (5) ile ucu (8) arasındaki el boyutuna normalize eğimi döndürür.

    Sağa yatırma -> +egim_x, sola yatırma -> -egim_x, aşağı yatırma -> +egim_y.
    """
    if len(koordinatlar) < 10:
        return 0.0, 0.0

    bilek = (float(koordinatlar[0][1]), float(koordinatlar[0][2]))
    orta_kok = (float(koordinatlar[9][1]), float(koordinatlar[9][2]))
    el_boyutu = noktalar_arasi_mesafe(bilek, orta_kok)
    if el_boyutu <= 1e-6:
        return 0.0, 0.0

    isaret_kok_x, isaret_kok_y = float(koordinatlar[5][1]), float(koordinatlar[5][2])
    isaret_uc_x, isaret_uc_y = float(koordinatlar[8][1]), float(koordinatlar[8][2])
    return (isaret_uc_x - isaret_kok_x) / el_boyutu, (isaret_uc_y - isaret_kok_y) / el_boyutu


class TouchpadMotoru:
    """İşaret parmağı için hassas nişan, yüksek ivme, anında fren, eğim ve kenar itmeli motor."""

    def __init__(
        self,
        el_filtre_min_alpha: float = 0.4,
        el_filtre_max_alpha: float = 0.9,
        hassasiyet_yavas: float = 1.4,
        hassasiyet_hizli: float = 24.0,
        hiz_esigi_px: float = 9.5,
        olu_bolge_px: float = 0.35,
        durma_esigi_px: float = 0.45,
        dikey_carpan: float = 1.2,
        referans_el_boyutu_px: float = 90.0,
        kenar_bolge_x: float = 0.16,
        kenar_bolge_y: float = 0.22,
        kenar_itme_hizi_px: float = 32.0,
        egim_esik_x: float = 0.48,
        egim_esik_y_asagi: float = 0.18,
        egim_itme_hizi_px: float = 34.0,
    ) -> None:
        self.el_filtre_min_alpha = max(0.05, min(1.0, el_filtre_min_alpha))
        self.el_filtre_max_alpha = max(self.el_filtre_min_alpha, min(1.0, el_filtre_max_alpha))
        self.hassasiyet_yavas = hassasiyet_yavas
        self.hassasiyet_hizli = hassasiyet_hizli
        self.hiz_esigi_px = max(hiz_esigi_px, 1e-6)
        self.olu_bolge_px = max(0.0, olu_bolge_px)
        self.durma_esigi_px = max(0.0, durma_esigi_px)
        self.dikey_carpan = max(0.5, dikey_carpan)
        self.referans_el_boyutu_px = max(20.0, referans_el_boyutu_px)
        self.kenar_bolge_x = max(0.01, min(0.45, kenar_bolge_x))
        self.kenar_bolge_y = max(0.01, min(0.45, kenar_bolge_y))
        self.kenar_itme_hizi_px = max(0.0, kenar_itme_hizi_px)
        self.egim_esik_x = max(0.1, egim_esik_x)
        self.egim_esik_y_asagi = egim_esik_y_asagi
        self.egim_itme_hizi_px = max(0.0, egim_itme_hizi_px)
        self._filtre_el_x: float | None = None
        self._filtre_el_y: float | None = None
        self._onceki_filtre_x: float | None = None
        self._onceki_filtre_y: float | None = None
        self._onceki_ham_x: float | None = None
        self._onceki_ham_y: float | None = None
        self._onceki_dx: float = 0.0
        self._onceki_dy: float = 0.0

    def _egim_itmesi_hesapla(self, egim_x: float, egim_y: float) -> tuple[float, float]:
        """İşaret parmağı belirgin sağa/sola/aşağı yatırıldığında o yöne akıcı itme üretir."""
        itme_x = 0.0
        if egim_x > self.egim_esik_x:
            guc = min(1.0, (egim_x - self.egim_esik_x) / 0.45)
            itme_x = self.egim_itme_hizi_px * (guc**1.3)
        elif egim_x < -self.egim_esik_x:
            guc = min(1.0, (-egim_x - self.egim_esik_x) / 0.45)
            itme_x = -self.egim_itme_hizi_px * (guc**1.3)

        itme_y = 0.0
        if egim_y > self.egim_esik_y_asagi:
            guc = min(1.0, (egim_y - self.egim_esik_y_asagi) / 0.45)
            itme_y = self.egim_itme_hizi_px * (guc**1.3)

        return itme_x, itme_y

    def _kenar_itmesi_hesapla(
        self,
        el_x: float,
        el_y: float,
        kamera_genislik: int,
        kamera_yukseklik: int,
    ) -> tuple[float, float]:
        """El kamera kenarına yaklaştıkça o yöne doğru pürüzsüz ivmelenen itme üretir."""
        nx = float(np.clip(el_x / max(kamera_genislik, 1), 0.0, 1.0))
        ny = float(np.clip(el_y / max(kamera_yukseklik, 1), 0.0, 1.0))

        itme_x = 0.0
        if nx < self.kenar_bolge_x:
            guc = (self.kenar_bolge_x - nx) / self.kenar_bolge_x
            itme_x = -self.kenar_itme_hizi_px * (guc**1.5)
        elif nx > 1.0 - self.kenar_bolge_x:
            guc = (nx - (1.0 - self.kenar_bolge_x)) / self.kenar_bolge_x
            itme_x = self.kenar_itme_hizi_px * (guc**1.5)

        itme_y = 0.0
        if ny < self.kenar_bolge_y:
            guc = (self.kenar_bolge_y - ny) / self.kenar_bolge_y
            itme_y = -self.kenar_itme_hizi_px * (guc**1.5)
        elif ny > 1.0 - self.kenar_bolge_y:
            guc = (ny - (1.0 - self.kenar_bolge_y)) / self.kenar_bolge_y
            itme_y = self.kenar_itme_hizi_px * (guc**1.5)

        return itme_x, itme_y

    def guncelle(
        self,
        el_x: float,
        el_y: float,
        mevcut_fare_x: float,
        mevcut_fare_y: float,
        kamera_genislik: int,
        kamera_yukseklik: int,
        ekran_genislik: int,
        ekran_yukseklik: int,
        hareket_izni: bool = True,
        el_boyutu_px: float | None = None,
        parmak_egimi: tuple[float, float] = (0.0, 0.0),
    ) -> tuple[float, float, tuple[float, float]]:
        """Yeni fare konumunu ve aktif kenar/eğim itmesi vektörünü (itme_x, itme_y) döndürür."""
        if self._filtre_el_x is None or self._filtre_el_y is None:
            self._filtre_el_x = float(el_x)
            self._filtre_el_y = float(el_y)
            self._onceki_filtre_x = self._filtre_el_x
            self._onceki_filtre_y = self._filtre_el_y
            self._onceki_ham_x = float(el_x)
            self._onceki_ham_y = float(el_y)
            self._onceki_dx = 0.0
            self._onceki_dy = 0.0
            return float(mevcut_fare_x), float(mevcut_fare_y), (0.0, 0.0)

        assert self._onceki_ham_x is not None and self._onceki_ham_y is not None
        ham_dx = float(el_x) - self._onceki_ham_x
        ham_dy = float(el_y) - self._onceki_ham_y
        ham_adim = math.hypot(ham_dx, ham_dy)
        self._onceki_ham_x = float(el_x)
        self._onceki_ham_y = float(el_y)

        egim_itme_x, egim_itme_y = self._egim_itmesi_hesapla(parmak_egimi[0], parmak_egimi[1])

        # Anında fren (zero overshoot): parmak gerçekten durduğunda EMA sürüklenmesini kes
        if ham_adim < self.durma_esigi_px:
            self._filtre_el_x = float(el_x)
            self._filtre_el_y = float(el_y)
            self._onceki_filtre_x = self._filtre_el_x
            self._onceki_filtre_y = self._filtre_el_y
            self._onceki_dx = 0.0
            self._onceki_dy = 0.0
            if not hareket_izni:
                return float(mevcut_fare_x), float(mevcut_fare_y), (0.0, 0.0)
            kenar_x, kenar_y = self._kenar_itmesi_hesapla(
                self._filtre_el_x, self._filtre_el_y, kamera_genislik, kamera_yukseklik
            )
            toplam_itme_x = kenar_x + egim_itme_x
            toplam_itme_y = kenar_y + egim_itme_y
            yeni_x = float(np.clip(mevcut_fare_x + toplam_itme_x, 0, ekran_genislik - 1))
            yeni_y = float(np.clip(mevcut_fare_y + toplam_itme_y, 0, ekran_yukseklik - 1))
            return yeni_x, yeni_y, (toplam_itme_x, toplam_itme_y)

        # Ani yön değişiminde filtre gecikmesini sıfırla
        ters_yon = (ham_dx * self._onceki_dx + ham_dy * self._onceki_dy) < 0.0
        if ters_yon:
            dinamik_alpha = self.el_filtre_max_alpha
        else:
            filtre_orani = min(1.0, ham_adim / self.hiz_esigi_px)
            dinamik_alpha = (
                self.el_filtre_min_alpha
                + (self.el_filtre_max_alpha - self.el_filtre_min_alpha) * filtre_orani
            )

        self._filtre_el_x = self._filtre_el_x + dinamik_alpha * (el_x - self._filtre_el_x)
        self._filtre_el_y = self._filtre_el_y + dinamik_alpha * (el_y - self._filtre_el_y)

        assert self._onceki_filtre_x is not None and self._onceki_filtre_y is not None
        dx = self._filtre_el_x - self._onceki_filtre_x
        dy = self._filtre_el_y - self._onceki_filtre_y
        self._onceki_filtre_x = self._filtre_el_x
        self._onceki_filtre_y = self._filtre_el_y
        self._onceki_dx = ham_dx
        self._onceki_dy = ham_dy

        if not hareket_izni:
            return float(mevcut_fare_x), float(mevcut_fare_y), (0.0, 0.0)

        olcek_telafisi = 1.0
        if el_boyutu_px is not None and el_boyutu_px > 10.0:
            olcek_telafisi = float(np.clip(self.referans_el_boyutu_px / el_boyutu_px, 0.65, 1.8))

        adim = math.hypot(dx, dy)
        hareket_x = 0.0
        hareket_y = 0.0
        if adim > self.olu_bolge_px:
            etkili_adim = adim - self.olu_bolge_px
            olcek = etkili_adim / adim
            oran = min(1.0, (etkili_adim * olcek_telafisi) / self.hiz_esigi_px)
            # Hassas nişan (1.4x) -> hızlı savurmada tek hamlede tüm ekran (24x)
            hassasiyet = (
                self.hassasiyet_yavas
                + (self.hassasiyet_hizli - self.hassasiyet_yavas) * (oran**1.6)
            ) * olcek_telafisi
            hareket_x = dx * olcek * hassasiyet
            hareket_y = dy * olcek * hassasiyet * self.dikey_carpan

        kenar_x, kenar_y = self._kenar_itmesi_hesapla(
            self._filtre_el_x, self._filtre_el_y, kamera_genislik, kamera_yukseklik
        )
        toplam_itme_x = kenar_x + egim_itme_x
        toplam_itme_y = kenar_y + egim_itme_y

        yeni_x = float(np.clip(mevcut_fare_x + hareket_x + toplam_itme_x, 0, ekran_genislik - 1))
        yeni_y = float(np.clip(mevcut_fare_y + hareket_y + toplam_itme_y, 0, ekran_yukseklik - 1))
        return yeni_x, yeni_y, (toplam_itme_x, toplam_itme_y)

    def sifirla(self) -> None:
        self._filtre_el_x = None
        self._filtre_el_y = None
        self._onceki_filtre_x = None
        self._onceki_filtre_y = None
        self._onceki_ham_x = None
        self._onceki_ham_y = None
        self._onceki_dx = 0.0
        self._onceki_dy = 0.0


class OneEuroFiltre:
    """One-Euro adaptif filtre: yavaşken titremeyi siler, hızlıyken gecikmeyi sıfırlar."""

    def __init__(
        self,
        min_cutoff: float = 1.4,
        beta: float = 0.05,
        d_cutoff: float = 1.0,
    ) -> None:
        self.min_cutoff = max(0.01, min_cutoff)
        self.beta = max(0.0, beta)
        self.d_cutoff = max(0.01, d_cutoff)
        self._x_prev: float | None = None
        self._dx_prev: float = 0.0

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * max(cutoff, 1e-6))
        return 1.0 / (1.0 + tau / max(dt, 1e-4))

    def uygula(self, deger: float, dt: float) -> float:
        if self._x_prev is None:
            self._x_prev = float(deger)
            self._dx_prev = 0.0
            return self._x_prev

        dt_guvenli = max(dt, 1e-4)
        dx = (deger - self._x_prev) / dt_guvenli
        a_d = self._alpha(self.d_cutoff, dt_guvenli)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev

        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt_guvenli)
        x_hat = a * deger + (1.0 - a) * self._x_prev

        self._x_prev = x_hat
        self._dx_prev = dx_hat
        return x_hat

    def sifirla(self) -> None:
        self._x_prev = None
        self._dx_prev = 0.0


class KayanEkranMotoru:
    """El boyutuna ölçekli, kayan mini-ekran + Akıllı Hassas Nişan (Precision Assist) motoru.

    Küçük parmak/bilek hareketiyle tüm 16:9 masaüstüne birebir hakimiyet sağlar; imleç
    yavaşladığında veya üst çubuktaki küçük X/sekme butonlarında otomatik mikro-hassasiyete
    geçerek hedefe nokta atışı oturmayı kolaylaştırır.
    """

    def __init__(
        self,
        kutu_genislik_orani: float = 1.12,
        kutu_yukseklik_orani: float = 0.68,
        kutu_overscan: float = 0.08,
        referans_el_boyutu_px: float = 90.0,
        filtre_min_cutoff: float = 1.0,
        filtre_beta: float = 2.2,
        olu_bolge_px: float = 1.5,
        nisan_hiz_esigi_px_sn: float = 160.0,
        nisan_cikis_hiz_px_sn: float = 340.0,
        nisan_carpan: float = 0.6,
        ust_cubuk_yukseklik_px: int = 64,
        ust_cubuk_nisan_carpan: float = 0.52,
        egim_esik_x: float = 0.52,
        egim_esik_y_asagi: float = 0.22,
        tamamlama_hizi_px: float = 0.0,
    ) -> None:
        self.kutu_genislik_orani = max(0.8, kutu_genislik_orani)
        self.kutu_yukseklik_orani = max(0.5, kutu_yukseklik_orani)
        self.kutu_overscan = max(0.0, min(0.2, kutu_overscan))
        self.referans_el_boyutu_px = max(20.0, referans_el_boyutu_px)
        self.olu_bolge_px = max(0.0, olu_bolge_px)
        self.nisan_hiz_esigi_px_sn = max(20.0, nisan_hiz_esigi_px_sn)
        self.nisan_cikis_hiz_px_sn = max(self.nisan_hiz_esigi_px_sn + 40.0, nisan_cikis_hiz_px_sn)
        self.nisan_carpan = max(0.25, min(1.0, nisan_carpan))
        self.ust_cubuk_yukseklik_px = max(0, ust_cubuk_yukseklik_px)
        self.ust_cubuk_nisan_carpan = max(0.25, min(1.0, ust_cubuk_nisan_carpan))
        self.egim_esik_x = max(0.15, egim_esik_x)
        self.egim_esik_y_asagi = egim_esik_y_asagi
        self.tamamlama_hizi_px = max(0.0, tamamlama_hizi_px)
        self._filtre_x = OneEuroFiltre(min_cutoff=filtre_min_cutoff, beta=filtre_beta)
        self._filtre_y = OneEuroFiltre(min_cutoff=filtre_min_cutoff, beta=filtre_beta)
        self._merkez_x: float | None = None
        self._merkez_y: float | None = None
        self._onceki_el_x: float | None = None
        self._onceki_el_y: float | None = None
        self._onceki_hedef_x: float | None = None
        self._onceki_hedef_y: float | None = None
        self._nisan_gucu: float = 0.0
        self._son_kutu_w: float = self.referans_el_boyutu_px * self.kutu_genislik_orani
        self._son_kutu_h: float = self.referans_el_boyutu_px * self.kutu_yukseklik_orani

    @property
    def nisan_aktif(self) -> bool:
        """Hassas nişan yardımının (sniper assist) şu an belirgin biçimde aktif olup olmadığı."""
        return self._nisan_gucu >= 0.35

    def kutu_sinirlari(self) -> tuple[float, float, float, float] | None:
        """Görselleştirme için aktif sanal ekran kutusunun (x1, y1, x2, y2) sınırlarını döndürür."""
        if self._merkez_x is None or self._merkez_y is None:
            return None
        yarim_w = self._son_kutu_w / 2.0
        yarim_h = self._son_kutu_h / 2.0
        return (
            self._merkez_x - yarim_w,
            self._merkez_y - yarim_h,
            self._merkez_x + yarim_w,
            self._merkez_y + yarim_h,
        )

    def _egim_tamamlama_hesapla(self, parmak_egimi: tuple[float, float]) -> tuple[float, float]:
        """Parmağın hareket alanı bittiğinde o yöne yatık tutarak son mesafeyi akıcı tamamlar."""
        egim_x, egim_y = parmak_egimi
        itme_x = 0.0
        if egim_x > self.egim_esik_x:
            guc = min(1.0, (egim_x - self.egim_esik_x) / 0.4)
            itme_x = self.tamamlama_hizi_px * (guc**1.2)
        elif egim_x < -self.egim_esik_x:
            guc = min(1.0, (-egim_x - self.egim_esik_x) / 0.4)
            itme_x = -self.tamamlama_hizi_px * (guc**1.2)

        itme_y = 0.0
        if egim_y > self.egim_esik_y_asagi:
            guc = min(1.0, (egim_y - self.egim_esik_y_asagi) / 0.4)
            itme_y = self.tamamlama_hizi_px * (guc**1.2)
        return itme_x, itme_y

    def guncelle(
        self,
        el_x: float,
        el_y: float,
        mevcut_fare_x: float,
        mevcut_fare_y: float,
        ekran_genislik: int,
        ekran_yukseklik: int,
        dt: float = 1.0 / 30.0,
        hareket_izni: bool = True,
        el_boyutu_px: float | None = None,
        ekstra_yavaslatma: float = 1.0,
        parmak_egimi: tuple[float, float] = (0.0, 0.0),
    ) -> tuple[float, float]:
        """İşaret parmağı konumunu kayan mini-ekran + hassas nişan ile ekran koordinatına eşler."""
        olcek_boyutu = (
            float(np.clip(el_boyutu_px, 45.0, 150.0))
            if el_boyutu_px is not None and el_boyutu_px > 10.0
            else self.referans_el_boyutu_px
        )
        hedef_w = olcek_boyutu * self.kutu_genislik_orani
        hedef_h = olcek_boyutu * self.kutu_yukseklik_orani

        # Kutu boyutu parmak eğiminde anlık dalgalanmasın diye çok yumuşak uyum sağlar
        self._son_kutu_w = self._son_kutu_w + 0.03 * (hedef_w - self._son_kutu_w)
        self._son_kutu_h = self._son_kutu_h + 0.03 * (hedef_h - self._son_kutu_h)
        yarim_w = self._son_kutu_w / 2.0
        yarim_h = self._son_kutu_h / 2.0

        if self._merkez_x is None or self._merkez_y is None:
            oran_x = float(np.clip(mevcut_fare_x / max(ekran_genislik - 1, 1), 0.0, 1.0))
            oran_y = float(np.clip(mevcut_fare_y / max(ekran_yukseklik - 1, 1), 0.0, 1.0))
            self._merkez_x = float(el_x) - (oran_x - 0.5) * self._son_kutu_w
            self._merkez_y = float(el_y) - (oran_y - 0.5) * self._son_kutu_h
            self._onceki_el_x = float(el_x)
            self._onceki_el_y = float(el_y)
            self._onceki_hedef_x = float(mevcut_fare_x)
            self._onceki_hedef_y = float(mevcut_fare_y)
            self._nisan_gucu = 0.0
            self._filtre_x.sifirla()
            self._filtre_y.sifirla()
            self._filtre_x.uygula(oran_x, dt)
            self._filtre_y.uygula(oran_y, dt)
            return float(mevcut_fare_x), float(mevcut_fare_y)

        if not hareket_izni:
            self._onceki_el_x = float(el_x)
            self._onceki_el_y = float(el_y)
            return float(mevcut_fare_x), float(mevcut_fare_y)

        # Tek karelik hayalet sıçrama koruması (outlier clamp) -> imleç ışınlanmaz
        if self._onceki_el_x is not None and self._onceki_el_y is not None:
            max_adim = max(self._son_kutu_w * 0.35, 35.0)
            adim_x = float(el_x) - self._onceki_el_x
            adim_y = float(el_y) - self._onceki_el_y
            adim_uzunluk = math.hypot(adim_x, adim_y)
            if adim_uzunluk > max_adim:
                olcek = max_adim / adim_uzunluk
                el_x = self._onceki_el_x + adim_x * olcek
                el_y = self._onceki_el_y + adim_y * olcek
        self._onceki_el_x = float(el_x)
        self._onceki_el_y = float(el_y)

        # Parmak kutu dışına taşıyorsa kutu elinle birlikte kayar (çerçeveden çıkma imkansız)
        if el_x < self._merkez_x - yarim_w:
            self._merkez_x = el_x + yarim_w
        elif el_x > self._merkez_x + yarim_w:
            self._merkez_x = el_x - yarim_w

        if el_y < self._merkez_y - yarim_h:
            self._merkez_y = el_y + yarim_h
        elif el_y > self._merkez_y + yarim_h:
            self._merkez_y = el_y - yarim_h

        sol = self._merkez_x - yarim_w
        ust = self._merkez_y - yarim_h
        ham_x = (el_x - sol) / max(self._son_kutu_w, 1e-6)
        ham_y = (el_y - ust) / max(self._son_kutu_h, 1e-6)

        os_pay = self.kutu_overscan
        norm_x = float(np.clip((ham_x - os_pay) / max(1.0 - 2.0 * os_pay, 1e-6), 0.0, 1.0))
        norm_y = float(np.clip((ham_y - os_pay) / max(1.0 - 2.0 * os_pay, 1e-6), 0.0, 1.0))

        # One-Euro filtreyi normalize [0..1] uzayında uygula
        filtreli_nx = self._filtre_x.uygula(norm_x, dt)
        filtreli_ny = self._filtre_y.uygula(norm_y, dt)

        hedef_x = filtreli_nx * (ekran_genislik - 1)
        hedef_y = filtreli_ny * (ekran_yukseklik - 1)

        assert self._onceki_hedef_x is not None and self._onceki_hedef_y is not None
        delta_x = hedef_x - self._onceki_hedef_x
        delta_y = hedef_y - self._onceki_hedef_y
        self._onceki_hedef_x = hedef_x
        self._onceki_hedef_y = hedef_y

        # Akıllı Hassas Nişan: yavaş odaklanmada mikro-hassasiyete geç, hızlı harekette hemen çık
        dt_guvenli = max(dt, 1e-4)
        anlik_hiz = math.hypot(delta_x, delta_y) / dt_guvenli
        ust_cubukta = mevcut_fare_y <= self.ust_cubuk_yukseklik_px

        if anlik_hiz <= self.nisan_hiz_esigi_px_sn:
            artis = 0.24 if ust_cubukta else 0.14
            self._nisan_gucu = min(1.0, self._nisan_gucu + artis)
        elif anlik_hiz >= self.nisan_cikis_hiz_px_sn:
            self._nisan_gucu = 0.0
        else:
            self._nisan_gucu = max(0.0, self._nisan_gucu - 0.2)

        hedef_carpan = self.ust_cubuk_nisan_carpan if ust_cubukta else self.nisan_carpan
        nisan_etkin = 1.0 - self._nisan_gucu * (1.0 - hedef_carpan)
        # Çift çarparak imleci kilitlemek yerine min() ile akıcı ve seri kontrol koru
        etkin_carpan = min(nisan_etkin, max(0.45, min(1.0, ekstra_yavaslatma)))

        # Parmağın fiziksel alanı bittiğinde eğimle son mesafeyi tamamla (Reach Assist)
        itme_x, itme_y = self._egim_tamamlama_hesapla(parmak_egimi)
        itme_var = abs(itme_x) > 0.05 or abs(itme_y) > 0.05

        if etkin_carpan < 0.99 or itme_var:
            yeni_x = mevcut_fare_x + delta_x * etkin_carpan + itme_x
            yeni_y = mevcut_fare_y + delta_y * etkin_carpan + itme_y
            yeni_x = float(np.clip(yeni_x, 0, ekran_genislik - 1))
            yeni_y = float(np.clip(yeni_y, 0, ekran_yukseklik - 1))
            # Kutu merkezini yeni imleçle senkron tut ki çıkarken hiç zıplama olmasın
            oran_yeni_x = yeni_x / max(ekran_genislik - 1, 1)
            oran_yeni_y = yeni_y / max(ekran_yukseklik - 1, 1)
            hedef_ham_x = os_pay + oran_yeni_x * (1.0 - 2.0 * os_pay)
            hedef_ham_y = os_pay + oran_yeni_y * (1.0 - 2.0 * os_pay)
            self._merkez_x = el_x - (hedef_ham_x - 0.5) * self._son_kutu_w
            self._merkez_y = el_y - (hedef_ham_y - 0.5) * self._son_kutu_h
        else:
            yeni_x = float(np.clip(hedef_x, 0, ekran_genislik - 1))
            yeni_y = float(np.clip(hedef_y, 0, ekran_yukseklik - 1))

        # Nişan modunda ölü bölge 0 -> küçük '+' ve 'X' tuşlarının yanında boşluğa yapışmaz
        etkin_olu_bolge = 0.0 if (self.nisan_aktif or itme_var) else self.olu_bolge_px
        if math.hypot(yeni_x - mevcut_fare_x, yeni_y - mevcut_fare_y) < etkin_olu_bolge:
            return float(mevcut_fare_x), float(mevcut_fare_y)

        return yeni_x, yeni_y

    def sifirla(self) -> None:
        self._merkez_x = None
        self._merkez_y = None
        self._onceki_el_x = None
        self._onceki_el_y = None
        self._onceki_hedef_x = None
        self._onceki_hedef_y = None
        self._nisan_gucu = 0.0
        self._filtre_x.sifirla()
        self._filtre_y.sifirla()


class GizliEkranMotoru:
    """Önündeki sabit gizli dokunmatik ekran gibi 1:1 parmak işaretine giden One-Euro motoru.

    Kutu kayması veya yavaşlatma gecikmesi olmadan, parmak ucu nereyi işaret ederse imleç
    birebir oraya gider; One-Euro Filter dururken titremeyi siler, hızlı harekette anlık tepki.
    """

    def __init__(
        self,
        sol_pay: float = 0.15,
        sag_pay: float = 0.15,
        ust_pay: float = 0.12,
        alt_pay: float = 0.18,
        filtre_min_cutoff: float = 1.4,
        filtre_beta: float = 4.5,
        olu_bolge_px: float = 1.5,
    ) -> None:
        self.sol_pay = max(0.0, min(0.4, sol_pay))
        self.sag_pay = max(0.0, min(0.4, sag_pay))
        self.ust_pay = max(0.0, min(0.4, ust_pay))
        self.alt_pay = max(0.0, min(0.4, alt_pay))
        self.olu_bolge_px = max(0.0, olu_bolge_px)
        self._filtre_x = OneEuroFiltre(min_cutoff=filtre_min_cutoff, beta=filtre_beta)
        self._filtre_y = OneEuroFiltre(min_cutoff=filtre_min_cutoff, beta=filtre_beta)
        self._onceki_x: float | None = None
        self._onceki_y: float | None = None

    def aktif_alan_pikselleri(
        self, kamera_genislik: int, kamera_yukseklik: int
    ) -> tuple[int, int, int, int]:
        """Kamera karesindeki 1:1 gizli dokunmatik ekranın (x1, y1, x2, y2) sınırlarını döner."""
        x1 = int(round(kamera_genislik * self.sol_pay))
        x2 = int(round(kamera_genislik * (1.0 - self.sag_pay)))
        y1 = int(round(kamera_yukseklik * self.ust_pay))
        y2 = int(round(kamera_yukseklik * (1.0 - self.alt_pay)))
        return x1, y1, x2, y2

    def guncelle(
        self,
        el_x: float,
        el_y: float,
        kamera_genislik: int,
        kamera_yukseklik: int,
        ekran_genislik: int,
        ekran_yukseklik: int,
        dt: float = 1.0 / 30.0,
        hareket_izni: bool = True,
    ) -> tuple[float, float]:
        """İşaret parmağı ucunu gizli dokunmatik ekrandaki birebir monitör pikseline eşler."""
        x1 = kamera_genislik * self.sol_pay
        x2 = kamera_genislik * (1.0 - self.sag_pay)
        y1 = kamera_yukseklik * self.ust_pay
        y2 = kamera_yukseklik * (1.0 - self.alt_pay)

        norm_x = float(np.clip((el_x - x1) / max(x2 - x1, 1e-6), 0.0, 1.0))
        norm_y = float(np.clip((el_y - y1) / max(y2 - y1, 1e-6), 0.0, 1.0))

        if not hareket_izni and self._onceki_x is not None and self._onceki_y is not None:
            return self._onceki_x, self._onceki_y

        fx = self._filtre_x.uygula(norm_x, dt) * (ekran_genislik - 1)
        fy = self._filtre_y.uygula(norm_y, dt) * (ekran_yukseklik - 1)

        if (
            self._onceki_x is not None
            and self._onceki_y is not None
            and math.hypot(fx - self._onceki_x, fy - self._onceki_y) < self.olu_bolge_px
        ):
            return self._onceki_x, self._onceki_y

        self._onceki_x = float(np.clip(fx, 0, ekran_genislik - 1))
        self._onceki_y = float(np.clip(fy, 0, ekran_yukseklik - 1))
        return self._onceki_x, self._onceki_y

    def sifirla(self) -> None:
        self._filtre_x.sifirla()
        self._filtre_y.sifirla()
        self._onceki_x = None
        self._onceki_y = None


def medyan_konum_hesapla(konumlar: Sequence[tuple[float, float]]) -> tuple[float, float]:
    """Son birkaç karenin medyan (ortanca) konumunu döndürerek tıklama anındaki sıçramayı eler."""
    if not konumlar:
        return 0.0, 0.0
    xs = sorted(p[0] for p in konumlar)
    ys = sorted(p[1] for p in konumlar)
    orta = len(konumlar) // 2
    if len(konumlar) % 2 == 1:
        return float(xs[orta]), float(ys[orta])
    return float((xs[orta - 1] + xs[orta]) * 0.5), float((ys[orta - 1] + ys[orta]) * 0.5)


class HedefKorumaTamponu:
    """Tıklama anında baş parmak hareketinin oluşturduğu imleç kaymasını (recoil) geri alır.

    Son kısa zaman penceresindeki (ör. 180 ms) imleç geçmişini tutar; tıklama tetiklendiğinde
    baş parmak henüz gövdeyi itmeden hemen önceki kararlı nişan noktasının medyanına döner.
    """

    def __init__(
        self,
        pencere_sn: float = 0.18,
        guvenli_oran: float = 0.34,
        max_duzeltme_px: float = 85.0,
    ) -> None:
        self.pencere_sn = max(0.04, pencere_sn)
        self.guvenli_oran = max(0.15, guvenli_oran)
        self.max_duzeltme_px = max(5.0, max_duzeltme_px)
        self._kayitlar: list[tuple[float, float, float, float]] = []

    def kaydet(self, zaman: float, x: float, y: float, tik_orani: float) -> None:
        """Yeni kare konumunu ve o andaki baş parmak yaklaşım oranını kaydeder."""
        self._kayitlar.append((float(zaman), float(x), float(y), float(tik_orani)))
        sinir = zaman - self.pencere_sn
        while len(self._kayitlar) > 24 or (self._kayitlar and self._kayitlar[0][0] < sinir):
            self._kayitlar.pop(0)

    def kararli_hedef_bul(
        self, simdi: float, varsayilan_x: float, varsayilan_y: float
    ) -> tuple[float, float]:
        """Baş parmak darbesinden hemen önceki kararlı nişan noktasını döndürür."""
        sinir = simdi - self.pencere_sn
        guncel = [k for k in self._kayitlar if k[0] >= sinir]
        if not guncel:
            return float(varsayilan_x), float(varsayilan_y)

        # Baş parmak gövdeyi itmeden hemen önceki (tik_orani >= guvenli_oran) kararlı kareler
        temas_oncesi = [k for k in guncel if k[3] >= self.guvenli_oran]
        if temas_oncesi:
            adaylar = [(k[1], k[2]) for k in temas_oncesi[-4:]]
            hx, hy = medyan_konum_hesapla(adaylar)
            if math.hypot(hx - varsayilan_x, hy - varsayilan_y) <= self.max_duzeltme_px:
                return hx, hy

        # Çok hızlı savurma veya parmak zaten yakındaysa son karelerin medyanı ile sıçramayı ele
        son_adaylar = [(k[1], k[2]) for k in guncel[-4:]]
        return medyan_konum_hesapla(son_adaylar)

    def sifirla(self) -> None:
        self._kayitlar.clear()


class LazerIsaretMotoru:
    """Sürekli akışlı, titreşimsiz ve tek-aşama One-Euro lazer işaretçi motoru.

    Ani mod sıçramaları ve gürültü büyüten öngörüler olmadan, kararlı parmak ekseni (5-7-8),
    sakinleştirilmiş el ölçeği, tek-kare sıçrama koruması ve yumuşak titreme çapasıyla
    hem dururken hem oynatırken pürüzsüz kontrol sağlar.
    """

    def __init__(
        self,
        sol_pay: float = 0.24,
        sag_pay: float = 0.24,
        ust_pay: float = 0.25,
        alt_pay: float = 0.25,
        lazer_uzatma_x: float = 2.6,
        lazer_uzatma_y: float = 3.0,
        dikey_ofset_orani: float = 0.34,
        kose_guclendirme: float = 0.25,
        kose_stabilizasyon: float = 0.45,
        on_filtre_cutoff: float = 0.0,
        on_filtre_beta: float = 0.0,
        nisan_hiz_px_sn: float = 180.0,
        nisan_cikis_px_sn: float = 320.0,
        nisan_carpan: float = 0.55,
        ongoru_sn: float = 0.0,
        titreme_yaricap_px: float = 4.5,
        yumusak_gecis_px: float = 14.0,
        referans_el_boyutu_px: float = 90.0,
        filtre_min_cutoff: float = 0.85,
        filtre_beta: float = 4.2,
        olu_bolge_px: float = 2.0,
    ) -> None:
        self.sol_pay = max(0.0, min(0.4, sol_pay))
        self.sag_pay = max(0.0, min(0.4, sag_pay))
        self.ust_pay = max(0.0, min(0.4, ust_pay))
        self.alt_pay = max(0.0, min(0.4, alt_pay))
        self.lazer_uzatma_x = max(0.0, lazer_uzatma_x)
        self.lazer_uzatma_y = max(0.0, lazer_uzatma_y)
        self.dikey_ofset_orani = dikey_ofset_orani
        self.kose_guclendirme = max(0.0, min(0.6, kose_guclendirme))
        self.kose_stabilizasyon = max(0.0, min(0.85, kose_stabilizasyon))
        self.nisan_hiz_px_sn = max(20.0, nisan_hiz_px_sn)
        self.nisan_cikis_px_sn = max(self.nisan_hiz_px_sn + 40.0, nisan_cikis_px_sn)
        self.nisan_carpan = max(0.15, min(1.0, nisan_carpan))
        self.ongoru_sn = max(0.0, min(0.04, ongoru_sn))
        self.titreme_yaricap_px = max(0.0, titreme_yaricap_px)
        self.yumusak_gecis_px = max(self.titreme_yaricap_px + 2.0, yumusak_gecis_px)
        self.referans_el_boyutu_px = max(20.0, referans_el_boyutu_px)
        self._taban_min_cutoff = max(0.05, filtre_min_cutoff)
        self._taban_beta = max(0.0, filtre_beta)
        self.olu_bolge_px = max(0.0, olu_bolge_px)
        self._on_filtre_aktif = on_filtre_cutoff > 0.0

        of_cut = max(0.1, on_filtre_cutoff)
        of_beta = max(0.0, on_filtre_beta)
        self._kok_fx = OneEuroFiltre(min_cutoff=of_cut, beta=of_beta, d_cutoff=1.5)
        self._kok_fy = OneEuroFiltre(min_cutoff=of_cut, beta=of_beta, d_cutoff=1.5)
        self._uc_fx = OneEuroFiltre(min_cutoff=of_cut, beta=of_beta, d_cutoff=1.5)
        self._uc_fy = OneEuroFiltre(min_cutoff=of_cut, beta=of_beta, d_cutoff=1.5)

        # Dengeli türevli (d_cutoff=1.5) tek-aşama One-Euro: hareket ederken de gürültüyü yutar
        self._filtre_x = OneEuroFiltre(
            min_cutoff=self._taban_min_cutoff, beta=self._taban_beta, d_cutoff=1.5
        )
        self._filtre_y = OneEuroFiltre(
            min_cutoff=self._taban_min_cutoff, beta=self._taban_beta, d_cutoff=1.5
        )
        self._onceki_x: float | None = None
        self._onceki_y: float | None = None
        self._onceki_norm_x: float | None = None
        self._onceki_norm_y: float | None = None
        self._onceki_hedef_x: float | None = None
        self._onceki_hedef_y: float | None = None
        self._yumusak_el_boyutu: float | None = None
        self._nisan_gucu: float = 0.0
        self._yumusak_hiz: float = 0.0
        self._son_isaret_noktasi: tuple[float, float] | None = None

    @property
    def nisan_aktif(self) -> bool:
        """Küçük hedeflerde mikro-nişan durumunun aktif olup olmadığı."""
        return self._nisan_gucu >= 0.35

    @property
    def son_isaret_noktasi(self) -> tuple[float, float] | None:
        """Görsel lazer çizgisi için kamera koordinatlarında hesaplanan hedef noktası."""
        return self._son_isaret_noktasi

    def aktif_alan_pikselleri(
        self, kamera_genislik: int, kamera_yukseklik: int
    ) -> tuple[int, int, int, int]:
        x1 = int(round(kamera_genislik * self.sol_pay))
        x2 = int(round(kamera_genislik * (1.0 - self.sag_pay)))
        y1 = int(round(kamera_yukseklik * self.ust_pay))
        y2 = int(round(kamera_yukseklik * (1.0 - self.alt_pay)))
        return x1, y1, x2, y2

    def guncelle(
        self,
        kok_x: float,
        kok_y: float,
        uc_x: float,
        uc_y: float,
        el_boyutu_px: float,
        kamera_genislik: int,
        kamera_yukseklik: int,
        ekran_genislik: int,
        ekran_yukseklik: int,
        dt: float = 1.0 / 60.0,
        hareket_izni: bool = True,
        tiklama_yaklasimi: float = 0.0,
        eklem6: tuple[float, float] | None = None,
        eklem7: tuple[float, float] | None = None,
    ) -> tuple[float, float]:
        """Parmak ışınını oynatırken de titremeden ve kopmadan monitör pikseline çevirir."""
        del eklem6  # Kısa 5->6 parçası açısal gürültüyü büyüttüğü için kullanılmaz
        kw = max(float(kamera_genislik), 1.0)
        kh = max(float(kamera_yukseklik), 1.0)
        dt_guvenli = max(dt, 1e-4)
        yaklasim = max(0.0, min(1.0, float(tiklama_yaklasimi)))

        # 1. Aşama: Sakinleştirilmiş el boyutu (bilek eğiminde ani ölçek dalgalanmasını önler)
        guvenli_el = max(float(el_boyutu_px), 30.0)
        if self._yumusak_el_boyutu is None:
            self._yumusak_el_boyutu = guvenli_el
        else:
            self._yumusak_el_boyutu = self._yumusak_el_boyutu * 0.96 + guvenli_el * 0.04

        if self._on_filtre_aktif:
            fkok_x = self._kok_fx.uygula(float(kok_x) / kw, dt_guvenli) * kw
            fkok_y = self._kok_fy.uygula(float(kok_y) / kh, dt_guvenli) * kh
            fuc_x = self._uc_fx.uygula(float(uc_x) / kw, dt_guvenli) * kw
            fuc_y = self._uc_fy.uygula(float(uc_y) / kh, dt_guvenli) * kh
        else:
            fkok_x, fkok_y = float(kok_x), float(kok_y)
            fuc_x, fuc_y = float(uc_x), float(uc_y)

        if eklem7 is not None:
            # 5 -> 7 ve 5 -> 8 harmanı: uçtaki (8) tek-kare titremesini hafifçe bastırır
            e7_x, e7_y = float(eklem7[0]), float(eklem7[1])
            govde_yon_x = (e7_x - fkok_x) / 0.77
            govde_yon_y = (e7_y - fkok_y) / 0.77
            ham_yon_x = 0.72 * (fuc_x - fkok_x) + 0.28 * govde_yon_x
            ham_yon_y = 0.72 * (fuc_y - fkok_y) + 0.28 * govde_yon_y
            kararli_uc_x = 0.75 * fuc_x + 0.25 * (fkok_x + govde_yon_x)
            kararli_uc_y = 0.75 * fuc_y + 0.25 * (fkok_y + govde_yon_y)
        else:
            ham_yon_x = fuc_x - fkok_x
            ham_yon_y = fuc_y - fkok_y
            kararli_uc_x, kararli_uc_y = fuc_x, fuc_y

        mesafe_olcek = float(
            np.clip(self.referans_el_boyutu_px / self._yumusak_el_boyutu, 0.80, 1.30)
        )
        yon_x = ham_yon_x * mesafe_olcek
        yon_y = (ham_yon_y + self._yumusak_el_boyutu * self.dikey_ofset_orani) * mesafe_olcek

        isaret_x = kararli_uc_x + yon_x * self.lazer_uzatma_x
        isaret_y = kararli_uc_y + yon_y * self.lazer_uzatma_y
        self._son_isaret_noktasi = (
            float(np.clip(isaret_x, 0, kamera_genislik - 1)),
            float(np.clip(isaret_y, 0, kamera_yukseklik - 1)),
        )

        if not hareket_izni and self._onceki_x is not None and self._onceki_y is not None:
            return self._onceki_x, self._onceki_y

        x1 = kamera_genislik * self.sol_pay
        x2 = kamera_genislik * (1.0 - self.sag_pay)
        y1 = kamera_yukseklik * self.ust_pay
        y2 = kamera_yukseklik * (1.0 - self.alt_pay)

        # 2. Aşama: Daire -> Kare köşe güçlendirmesi + tek-kare hayalet sıçrama sınırlayıcı
        ham_nx = (isaret_x - x1) / max(x2 - x1, 1e-6)
        ham_ny = (isaret_y - y1) / max(y2 - y1, 1e-6)
        cx = (ham_nx - 0.5) * 2.0
        cy = (ham_ny - 0.5) * 2.0
        kose_carpan = 1.0 + self.kose_guclendirme * min(abs(cx), abs(cy))
        norm_x = float(np.clip(0.5 + (cx * kose_carpan) * 0.5, 0.0, 1.0))
        norm_y = float(np.clip(0.5 + (cy * kose_carpan) * 0.5, 0.0, 1.0))

        if (
            self._onceki_norm_x is not None
            and self._onceki_norm_y is not None
            and dt_guvenli < 0.06
        ):
            # MediaPipe tek karelik anormal sıçrama yaparsa (>0.24 ekran/kare) yumuşak kırp
            dx_n = norm_x - self._onceki_norm_x
            dy_n = norm_y - self._onceki_norm_y
            norm_adim = math.hypot(dx_n, dy_n)
            if norm_adim > 0.24:
                olcek_n = 0.24 / norm_adim
                norm_x = self._onceki_norm_x + dx_n * olcek_n
                norm_y = self._onceki_norm_y + dy_n * olcek_n
        self._onceki_norm_x = norm_x
        self._onceki_norm_y = norm_y

        # 3. Aşama: Tek, sürekli One-Euro filtre (hareket ederken de 10-30Hz titremeyi temizler)
        kenar_uzaklik = max(abs(norm_x - 0.5), abs(norm_y - 0.5)) * 2.0
        kose_yakinligi = max(0.0, (kenar_uzaklik - 0.60) / 0.40)
        sakinlestirme = max(
            0.16,
            (1.0 - self.kose_stabilizasyon * kose_yakinligi) * (1.0 - 0.80 * yaklasim),
        )
        self._filtre_x.min_cutoff = self._taban_min_cutoff * sakinlestirme
        self._filtre_y.min_cutoff = self._taban_min_cutoff * sakinlestirme
        beta_olcek = max(0.16, 1.0 - 0.80 * yaklasim)
        self._filtre_x.beta = self._taban_beta * beta_olcek
        self._filtre_y.beta = self._taban_beta * beta_olcek

        hedef_x = self._filtre_x.uygula(norm_x, dt_guvenli) * (ekran_genislik - 1)
        hedef_y = self._filtre_y.uygula(norm_y, dt_guvenli) * (ekran_yukseklik - 1)

        def _isaret_noktasini_esitle(px: float, py: float) -> None:
            son_nx = px / max(ekran_genislik - 1, 1)
            son_ny = py / max(ekran_yukseklik - 1, 1)
            self._son_isaret_noktasi = (
                float(x1 + son_nx * (x2 - x1)),
                float(y1 + son_ny * (y2 - y1)),
            )

        if self._onceki_x is None or self._onceki_y is None:
            self._onceki_x = float(np.clip(hedef_x, 0, ekran_genislik - 1))
            self._onceki_y = float(np.clip(hedef_y, 0, ekran_yukseklik - 1))
            self._onceki_hedef_x = hedef_x
            self._onceki_hedef_y = hedef_y
            self._nisan_gucu = 0.0
            self._yumusak_hiz = 0.0
            _isaret_noktasini_esitle(self._onceki_x, self._onceki_y)
            return self._onceki_x, self._onceki_y

        assert self._onceki_hedef_x is not None and self._onceki_hedef_y is not None
        delta_x = hedef_x - self._onceki_hedef_x
        delta_y = hedef_y - self._onceki_hedef_y
        self._onceki_hedef_x = hedef_x
        self._onceki_hedef_y = hedef_y

        anlik_hiz = math.hypot(delta_x, delta_y) / dt_guvenli
        self._yumusak_hiz = self._yumusak_hiz * 0.65 + anlik_hiz * 0.35

        if anlik_hiz >= self.nisan_cikis_px_sn:
            self._nisan_gucu = 0.0
        elif anlik_hiz <= self.nisan_hiz_px_sn and self._yumusak_hiz <= self.nisan_cikis_px_sn:
            self._nisan_gucu = min(1.0, self._nisan_gucu + 0.18)
        else:
            self._nisan_gucu = max(0.0, self._nisan_gucu - 0.30)

        # 4. Aşama: Sürekli Titreme Çapası (ani mod geçişi yok — zıplamasız yağ gibi akış)
        fark_x = hedef_x - self._onceki_x
        fark_y = hedef_y - self._onceki_y
        fark_mesafe = math.hypot(fark_x, fark_y)

        ic_yaricap = self.titreme_yaricap_px * (1.0 + 1.6 * yaklasim)
        dis_yaricap = max(self.yumusak_gecis_px, ic_yaricap + 4.0)

        if fark_mesafe <= ic_yaricap:
            _isaret_noktasini_esitle(self._onceki_x, self._onceki_y)
            return self._onceki_x, self._onceki_y

        if fark_mesafe < dis_yaricap:
            oran = (fark_mesafe - ic_yaricap) / max(dis_yaricap - ic_yaricap, 1e-6)
            # Çapa dışına çıkınca ani zıplama olmadan yumuşak karesel geçiş
            gecis_adim = (fark_mesafe - ic_yaricap) * (0.30 + 0.70 * oran)
            if yaklasim > 0.1:
                gecis_adim *= 1.0 - 0.75 * yaklasim
            olcek = gecis_adim / max(fark_mesafe, 1e-6)
            fx = self._onceki_x + fark_x * olcek
            fy = self._onceki_y + fark_y * olcek
        elif yaklasim > 0.15:
            # Baş parmak gövdeye yaklaşırken hedefi yüksek oranda sönümle
            yak_olcek = max(0.15, 1.0 - 0.80 * yaklasim)
            fx = self._onceki_x + fark_x * yak_olcek
            fy = self._onceki_y + fark_y * yak_olcek
        else:
            # Normal ve hızlı harekette tek-aşama One-Euro hedefine doğrudan akış
            ongoru_x = 0.0
            ongoru_y = 0.0
            if self.ongoru_sn > 0.0 and anlik_hiz > self.nisan_cikis_px_sn:
                hiz_orani = min(1.0, (anlik_hiz - self.nisan_cikis_px_sn) / 600.0)
                ham_ox = (delta_x / dt_guvenli) * self.ongoru_sn * hiz_orani
                ham_oy = (delta_y / dt_guvenli) * self.ongoru_sn * hiz_orani
                ongoru_mesafe = math.hypot(ham_ox, ham_oy)
                if ongoru_mesafe > 40.0:
                    olcek = 40.0 / ongoru_mesafe
                    ham_ox *= olcek
                    ham_oy *= olcek
                ongoru_x, ongoru_y = ham_ox, ham_oy
            fx = hedef_x + ongoru_x
            fy = hedef_y + ongoru_y

        self._onceki_x = float(np.clip(fx, 0, ekran_genislik - 1))
        self._onceki_y = float(np.clip(fy, 0, ekran_yukseklik - 1))
        _isaret_noktasini_esitle(self._onceki_x, self._onceki_y)
        return self._onceki_x, self._onceki_y

    def sifirla(self) -> None:
        self._kok_fx.sifirla()
        self._kok_fy.sifirla()
        self._uc_fx.sifirla()
        self._uc_fy.sifirla()
        self._filtre_x.sifirla()
        self._filtre_y.sifirla()
        self._onceki_x = None
        self._onceki_y = None
        self._onceki_norm_x = None
        self._onceki_norm_y = None
        self._onceki_hedef_x = None
        self._onceki_hedef_y = None
        self._yumusak_el_boyutu = None
        self._nisan_gucu = 0.0
        self._yumusak_hiz = 0.0
        self._son_isaret_noktasi = None


def kistirma_orani_hesapla(
    koordinatlar: Sequence[Sequence[int | float]],
) -> tuple[float, float, float]:
    """Baş parmak ucu (4) ile işaret parmağı ucu (8) veya üst boğumu (7) mesafesini oranlar.

    İşaret parmağını bükmeden baş parmağı yanına/ucuna dokundurmayı da güvenilir algılar.
    Dönüş: (ham_parmak_mesafesi, normalize_oran, el_boyutu_px)
    """
    if len(koordinatlar) < 10:
        return 0.0, 1.0, 0.0

    bilek = (float(koordinatlar[0][1]), float(koordinatlar[0][2]))
    bas_parmak = (float(koordinatlar[4][1]), float(koordinatlar[4][2]))
    isaret_bogum = (float(koordinatlar[7][1]), float(koordinatlar[7][2]))
    isaret_parmak = (float(koordinatlar[8][1]), float(koordinatlar[8][2]))
    orta_kok = (float(koordinatlar[9][1]), float(koordinatlar[9][2]))

    el_boyutu = noktalar_arasi_mesafe(bilek, orta_kok)
    uc_mesafe = noktalar_arasi_mesafe(bas_parmak, isaret_parmak)
    bogum_mesafe = noktalar_arasi_mesafe(bas_parmak, isaret_bogum)
    parmak_mesafesi = min(uc_mesafe, bogum_mesafe)

    if el_boyutu <= 1e-6:
        return parmak_mesafesi, 1.0, 0.0

    return parmak_mesafesi, parmak_mesafesi / el_boyutu, el_boyutu


def bas_parmak_tetik_orani(
    koordinatlar: Sequence[Sequence[int | float]],
) -> tuple[float, float, float]:
    """Baş parmak ucu (4) ile işaret kökü (5) / orta eklem (10) mesafesini avuç boyutuna oranlar.

    İşaret parmağı ucu (8) hiç kıpırdamadan baş parmağı içeri dokundurarak tıklama sağlar.
    Dönüş: (en_yakin_mesafe, normalize_oran, el_boyutu_px)
    """
    if len(koordinatlar) < 11:
        return 0.0, 1.0, 0.0

    bilek = (float(koordinatlar[0][1]), float(koordinatlar[0][2]))
    bas_uc = (float(koordinatlar[4][1]), float(koordinatlar[4][2]))
    isaret_kok = (float(koordinatlar[5][1]), float(koordinatlar[5][2]))
    orta_kok = (float(koordinatlar[9][1]), float(koordinatlar[9][2]))
    orta_eklem = (float(koordinatlar[10][1]), float(koordinatlar[10][2]))

    el_boyutu = noktalar_arasi_mesafe(bilek, orta_kok)
    mesafe = min(
        noktalar_arasi_mesafe(bas_uc, isaret_kok),
        noktalar_arasi_mesafe(bas_uc, orta_eklem),
    )

    if el_boyutu <= 1e-6:
        return mesafe, 1.0, 0.0

    return mesafe, mesafe / el_boyutu, el_boyutu


def isaret_govde_tik_orani(
    koordinatlar: Sequence[Sequence[int | float]],
) -> tuple[float, float, float]:
    """Baş parmak ucu (4) ile işaret gövdesi (6 -> 7.5 arası) mesafesini el boyutuna oranlar.

    Hem orta hem üst gövdeye yapılan küçük dokunuşları işaret ucu bükülmeden hassas algılar.
    Dönüş: (govde_mesafesi_px, normalize_oran, el_boyutu_px)
    """
    if len(koordinatlar) < 10:
        return 0.0, 1.0, 0.0

    bilek = (float(koordinatlar[0][1]), float(koordinatlar[0][2]))
    bas_uc = (float(koordinatlar[4][1]), float(koordinatlar[4][2]))
    govde_alt = (float(koordinatlar[6][1]), float(koordinatlar[6][2]))
    eklem_ust = (float(koordinatlar[7][1]), float(koordinatlar[7][2]))
    isaret_uc = (float(koordinatlar[8][1]), float(koordinatlar[8][2]))
    # Üst gövdeyi (7 ile 8'in orta noktasına kadar) kapsayarak küçük dokunuşları yakala
    govde_ust = ((eklem_ust[0] + isaret_uc[0]) * 0.5, (eklem_ust[1] + isaret_uc[1]) * 0.5)
    orta_kok = (float(koordinatlar[9][1]), float(koordinatlar[9][2]))

    el_boyutu = noktalar_arasi_mesafe(bilek, orta_kok)
    mesafe = nokta_segment_mesafesi(bas_uc, govde_alt, govde_ust)

    if el_boyutu <= 1e-6:
        return mesafe, 1.0, 0.0

    return mesafe, mesafe / el_boyutu, el_boyutu


class TiklamaDurumMakinesi:
    """Hızlı oran filtreli, histerezisli ve tıklama sonrası kısa kilitli kıstırma tıklaması."""

    def __init__(
        self,
        basla_orani: float = 0.36,
        birak_orani: float = 0.45,
        onay_karesi: int = 1,
        oran_filtre_alpha: float = 0.65,
        sonrasi_kilit_karesi: int = 3,
    ) -> None:
        if basla_orani >= birak_orani:
            raise ValueError("basla_orani, birak_orani değerinden küçük olmalıdır.")
        if onay_karesi < 1:
            raise ValueError("onay_karesi en az 1 olmalıdır.")
        self.basla_orani = basla_orani
        self.birak_orani = birak_orani
        self.onay_karesi = onay_karesi
        self.oran_filtre_alpha = max(0.1, min(1.0, oran_filtre_alpha))
        self.sonrasi_kilit_karesi = max(0, sonrasi_kilit_karesi)
        self.basili = False
        self._ardisik_sayac = 0
        self._filtre_oran: float | None = None
        self._kilit_sayaci = 0

    @property
    def filtreli_oran(self) -> float:
        return 1.0 if self._filtre_oran is None else self._filtre_oran

    @property
    def kilit_aktif(self) -> bool:
        return self.basili or self._kilit_sayaci > 0

    def guncelle(self, oran: float, ozel_birak_orani: float | None = None) -> bool:
        """Yeni kıstırma oranıyla durumu günceller; hızlı tıklama anında True döndürür."""
        if self._filtre_oran is None:
            self._filtre_oran = float(oran)
        else:
            a = self.oran_filtre_alpha
            self._filtre_oran = self._filtre_oran + a * (oran - self._filtre_oran)

        if self._kilit_sayaci > 0:
            self._kilit_sayaci -= 1

        if not self.basili:
            if self._filtre_oran < self.basla_orani:
                self._ardisik_sayac += 1
                if self._ardisik_sayac >= self.onay_karesi:
                    self.basili = True
                    self._ardisik_sayac = 0
                    self._kilit_sayaci = self.sonrasi_kilit_karesi
                    return True
            else:
                self._ardisik_sayac = 0
            return False

        aktif_birak = self.birak_orani if ozel_birak_orani is None else ozel_birak_orani
        if self._filtre_oran > aktif_birak:
            self.basili = False
            self._ardisik_sayac = 0
            self._kilit_sayaci = self.sonrasi_kilit_karesi
        return False

    def sifirla(self) -> None:
        self.basili = False
        self._ardisik_sayac = 0
        self._filtre_oran = None
        self._kilit_sayaci = 0


class CiftTikCapasi:
    """Kısa süre içinde yakın noktaya gelen 2. ve 3. tıkları ilk tıkın pikseline sabitler.

    Windows çift tıklama için <=4 piksel şartı arar; bu sınıf 2. tıkı ilk pikseline oturtur
    ve 3. hızlı tıkla sürükle-bırak modunun açılmasını destekler.
    """

    def __init__(
        self,
        pencere_sn: float = 0.5,
        yaricap_px: float = 45.0,
        uc_tik_penceresi_sn: float = 0.75,
    ) -> None:
        self.pencere_sn = max(0.05, pencere_sn)
        self.yaricap_px = max(0.0, yaricap_px)
        self.uc_tik_penceresi_sn = max(self.pencere_sn, uc_tik_penceresi_sn)
        self._son_konum: tuple[float, float] | None = None
        self._son_zaman: float = -1e9
        self._ilk_zaman: float = -1e9
        self._sayac: int = 0

    def tik_coz(self, x: float, y: float, simdi: float) -> tuple[float, float, bool]:
        """Tıklama konumunu çözer; dönüş: (hedef_x, hedef_y, cift_tik_mi)."""
        if (
            self._son_konum is not None
            and (simdi - self._son_zaman) <= self.pencere_sn
            and noktalar_arasi_mesafe((x, y), self._son_konum) <= self.yaricap_px
        ):
            hedef_x, hedef_y = self._son_konum
            self._son_konum = None
            self._son_zaman = -1e9
            self._sayac = 0
            return hedef_x, hedef_y, True

        self._son_konum = (float(x), float(y))
        self._son_zaman = simdi
        self._ilk_zaman = simdi
        self._sayac = 1
        return float(x), float(y), False

    def tik_coz_coklu(self, x: float, y: float, simdi: float) -> tuple[float, float, int]:
        """Ardışık tıkları sayar (1=tek, 2=çift, 3=üçlü/sürükle) ve aynı piksele hizalar."""
        yakin_mi = (
            self._son_konum is not None
            and noktalar_arasi_mesafe((x, y), self._son_konum) <= self.yaricap_px
        )
        if yakin_mi and self._sayac == 1 and (simdi - self._son_zaman) <= self.pencere_sn:
            assert self._son_konum is not None
            self._sayac = 2
            self._son_zaman = simdi
            return self._son_konum[0], self._son_konum[1], 2

        if yakin_mi and self._sayac == 2 and (simdi - self._ilk_zaman) <= self.uc_tik_penceresi_sn:
            assert self._son_konum is not None
            hedef_x, hedef_y = self._son_konum
            self.sifirla()
            return hedef_x, hedef_y, 3

        self._son_konum = (float(x), float(y))
        self._son_zaman = simdi
        self._ilk_zaman = simdi
        self._sayac = 1
        return float(x), float(y), 1

    def sifirla(self) -> None:
        self._son_konum = None
        self._son_zaman = -1e9
        self._ilk_zaman = -1e9
        self._sayac = 0


class TikVeSurukleKontrolcu:
    """Tek tık, çift tık ve sürükle-bırak işlemlerini birbirine karıştırmadan yönetir.

    - Kısa dokun-bırak (< surukleme_baslama_sn): sol tuşu basılı tutmadan tekil `sol_tik` üretir.
    - Kısa süre içinde 2. dokunuş: anında 1. tık pikseline sabitli `cift_tik` üretir, asla
      sürüklemeye geçmez.
    - Kesintisiz uzun tutma (>= surukleme_baslama_sn): `surukle_basla` / `surukle_bitir` üretir.
    """

    def __init__(
        self,
        surukleme_baslama_sn: float = 0.55,
        cift_tik_penceresi_sn: float = 0.65,
        cift_tik_yaricap_px: float = 70.0,
    ) -> None:
        self.surukleme_baslama_sn = max(0.15, surukleme_baslama_sn)
        self.cift_tik_penceresi_sn = max(0.1, cift_tik_penceresi_sn)
        self.cift_tik_yaricap_px = max(5.0, cift_tik_yaricap_px)
        self._onceki_basili = False
        self._basma_zamani = 0.0
        self._kilit_x = 0.0
        self._kilit_y = 0.0
        self._surukleme_aktif = False
        self._cift_tik_atildi = False
        self._son_tik_konum: tuple[float, float] | None = None
        self._son_tik_zamani = -1e9

    @property
    def surukleme_aktif(self) -> bool:
        return self._surukleme_aktif

    @property
    def kilit_aktif(self) -> bool:
        """Dokunuş sırasında (sürükleme başlamadan önce) imlecin sabit tutulup tutulmayacağı."""
        return self._onceki_basili and not self._surukleme_aktif

    def guncelle(
        self,
        basili: bool,
        hedef_x: float,
        hedef_y: float,
        simdi: float,
    ) -> tuple[str | None, float, float]:
        """Durumu günceller; dönüş: (olay, x, y).

        olay: None | "sol_tik" | "cift_tik" | "surukle_basla" | "surukle_bitir"
        """
        if basili and not self._onceki_basili:
            self._onceki_basili = True
            self._basma_zamani = simdi
            self._surukleme_aktif = False
            self._cift_tik_atildi = False

            if (
                self._son_tik_konum is not None
                and (simdi - self._son_tik_zamani) <= self.cift_tik_penceresi_sn
                and noktalar_arasi_mesafe((hedef_x, hedef_y), self._son_tik_konum)
                <= self.cift_tik_yaricap_px
            ):
                # 2. dokunuş: anında 1. tık pikseline çivili çift tık — sürüklemeye asla geçmez
                self._kilit_x, self._kilit_y = self._son_tik_konum
                self._son_tik_konum = None
                self._son_tik_zamani = -1e9
                self._cift_tik_atildi = True
                return "cift_tik", self._kilit_x, self._kilit_y

            self._kilit_x = float(hedef_x)
            self._kilit_y = float(hedef_y)
            return None, self._kilit_x, self._kilit_y

        if basili and self._onceki_basili:
            if (
                not self._cift_tik_atildi
                and not self._surukleme_aktif
                and (simdi - self._basma_zamani) >= self.surukleme_baslama_sn
            ):
                self._surukleme_aktif = True
                self._son_tik_konum = None
                self._son_tik_zamani = -1e9
                return "surukle_basla", self._kilit_x, self._kilit_y
            return None, self._kilit_x, self._kilit_y

        if not basili and self._onceki_basili:
            self._onceki_basili = False
            if self._surukleme_aktif:
                self._surukleme_aktif = False
                return "surukle_bitir", float(hedef_x), float(hedef_y)
            if self._cift_tik_atildi:
                self._cift_tik_atildi = False
                return None, self._kilit_x, self._kilit_y
            # Kısa dokun-bırak -> temiz atomik sol tık (sürükleme tetiklemeden)
            self._son_tik_konum = (self._kilit_x, self._kilit_y)
            self._son_tik_zamani = simdi
            return "sol_tik", self._kilit_x, self._kilit_y

        return None, float(hedef_x), float(hedef_y)

    def sifirla(self) -> None:
        self._onceki_basili = False
        self._basma_zamani = 0.0
        self._surukleme_aktif = False
        self._cift_tik_atildi = False
        self._son_tik_konum = None
        self._son_tik_zamani = -1e9


def sag_kaydirma_cubugu_bolgesinde_mi(
    x: float,
    ekran_genislik: int,
    kilit_genisligi_px: int = 36,
) -> bool:
    """Sürüklemenin ekranın en sağındaki dikey kaydırma çubuğunda başlayıp başlamadığını döner."""
    return x >= max(0, ekran_genislik - max(1, kilit_genisligi_px))


class KaydirmaMotoru:
    """4 parmak açıkken elin dikey hareketini akümülatörlü, pürüzsüz fare tekerleğine çevirir."""

    def __init__(
        self,
        hassasiyet: float = 9.0,
        olu_bolge_px: float = 1.2,
        filtre_alpha: float = 0.55,
    ) -> None:
        self.hassasiyet = max(0.5, hassasiyet)
        self.olu_bolge_px = max(0.0, olu_bolge_px)
        self.filtre_alpha = max(0.1, min(1.0, filtre_alpha))
        self._filtre_y: float | None = None
        self._onceki_y: float | None = None
        self._birikim: float = 0.0

    def guncelle(self, el_y: float) -> int:
        """Pozitif değer yukarı kaydırma, negatif değer aşağı kaydırma (Win32 wheel birimi)."""
        if self._filtre_y is None:
            self._filtre_y = float(el_y)
            self._onceki_y = self._filtre_y
            self._birikim = 0.0
            return 0

        self._filtre_y = self._filtre_y + self.filtre_alpha * (el_y - self._filtre_y)
        assert self._onceki_y is not None
        dy = self._filtre_y - self._onceki_y
        self._onceki_y = self._filtre_y

        if abs(dy) < self.olu_bolge_px:
            return 0

        # El aşağı inerse (dy > 0) sayfa aşağı (-), yukarı çıkarsa (dy < 0) sayfa yukarı (+)
        etkili = math.copysign(abs(dy) - self.olu_bolge_px, dy)
        self._birikim += -etkili * self.hassasiyet * 10.0
        adim = int(self._birikim)
        if adim != 0:
            self._birikim -= adim
        return adim

    def sifirla(self) -> None:
        self._filtre_y = None
        self._onceki_y = None
        self._birikim = 0.0


class SistemFaresi:
    """Windows'ta Win32 API, macOS'ta Quartz, diğer sistemlerde PyAutoGUI kullanır."""

    _MOUSEEVENTF_LEFTDOWN = 0x0002
    _MOUSEEVENTF_LEFTUP = 0x0004
    _MOUSEEVENTF_WHEEL = 0x0800

    def __init__(self, failsafe: bool = True) -> None:
        self._windows_mi = sys.platform == "win32"
        self._darwin_mi = False
        self._failsafe = failsafe
        self._son_x: int | None = None
        self._son_y: int | None = None
        self._sol_basili = False
        self._quartz = None
        self._pyautogui = None

        if self._windows_mi:
            self._user32 = ctypes.windll.user32
            # Yüksek DPI ekranlarda doğru çözünürlük için DPI farkındalığı
            with contextlib.suppress(Exception):
                self._user32.SetProcessDPIAware()
            return

        if sys.platform == "darwin":
            try:
                import Quartz

                self._quartz = Quartz
                self._darwin_mi = True
                return
            except ImportError:
                pass

        import pyautogui

        pyautogui.PAUSE = 0
        pyautogui.FAILSAFE = failsafe
        self._pyautogui = pyautogui

    @property
    def sol_basili(self) -> bool:
        return self._sol_basili

    def _quartz_fare_olayi(self, olay_tipi: int, x: float, y: float) -> None:
        assert self._quartz is not None
        olay = self._quartz.CGEventCreateMouseEvent(
            None, olay_tipi, (x, y), self._quartz.kCGMouseButtonLeft
        )
        if olay is not None:
            self._quartz.CGEventPost(self._quartz.kCGHIDEventTap, olay)

    def ekran_boyutu(self) -> tuple[int, int]:
        if self._windows_mi:
            return int(self._user32.GetSystemMetrics(0)), int(self._user32.GetSystemMetrics(1))
        if self._darwin_mi and self._quartz is not None:
            main_id = self._quartz.CGMainDisplayID()
            return (
                int(self._quartz.CGDisplayPixelsWide(main_id)),
                int(self._quartz.CGDisplayPixelsHigh(main_id)),
            )
        assert self._pyautogui is not None
        boyut = self._pyautogui.size()
        return int(boyut.width), int(boyut.height)

    def imlec_konumu(self) -> tuple[float, float]:
        """İmlecin ekrandaki anlık (x, y) konumunu döndürür."""
        if self._windows_mi:

            class _Point(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            pt = _Point()
            if self._user32.GetCursorPos(ctypes.byref(pt)):
                return float(pt.x), float(pt.y)
            w, h = self.ekran_boyutu()
            return w / 2.0, h / 2.0
        if self._darwin_mi and self._quartz is not None:
            ev = self._quartz.CGEventCreate(None)
            if ev is not None:
                loc = self._quartz.CGEventGetLocation(ev)
                return float(loc.x), float(loc.y)
            w, h = self.ekran_boyutu()
            return w / 2.0, h / 2.0
        assert self._pyautogui is not None
        pos = self._pyautogui.position()
        return float(pos.x), float(pos.y)

    def tasi(self, x: float, y: float) -> None:
        ix, iy = int(round(x)), int(round(y))
        if ix == self._son_x and iy == self._son_y:
            return
        self._son_x, self._son_y = ix, iy
        if self._windows_mi:
            self._user32.SetCursorPos(ix, iy)
        elif self._darwin_mi and self._quartz is not None:
            olay_tipi = (
                self._quartz.kCGEventLeftMouseDragged
                if self._sol_basili
                else self._quartz.kCGEventMouseMoved
            )
            self._quartz_fare_olayi(olay_tipi, float(ix), float(iy))
        else:
            assert self._pyautogui is not None
            if self._failsafe:
                w, h = self.ekran_boyutu()
                ix = max(1, min(w - 2, ix))
                iy = max(1, min(h - 2, iy))
                self._son_x, self._son_y = ix, iy
            with contextlib.suppress(self._pyautogui.FailSafeException):
                self._pyautogui.moveTo(ix, iy)

    def sol_bas(self) -> None:
        """Sol fare tuşunu basılı tutar (tıklama başlangıcı ve sürükle-bırak için)."""
        if self._sol_basili:
            return
        self._sol_basili = True
        if self._windows_mi:
            self._user32.mouse_event(self._MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        elif self._darwin_mi and self._quartz is not None:
            sx, sy = self.imlec_konumu()
            self._quartz_fare_olayi(self._quartz.kCGEventLeftMouseDown, sx, sy)
        else:
            assert self._pyautogui is not None
            with contextlib.suppress(self._pyautogui.FailSafeException):
                self._pyautogui.mouseDown(button="left")

    def sol_birak(self) -> None:
        """Basılı sol fare tuşunu güvenli şekilde serbest bırakır."""
        if not self._sol_basili:
            return
        self._sol_basili = False
        if self._windows_mi:
            self._user32.mouse_event(self._MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        elif self._darwin_mi and self._quartz is not None:
            sx, sy = self.imlec_konumu()
            self._quartz_fare_olayi(self._quartz.kCGEventLeftMouseUp, sx, sy)
        else:
            assert self._pyautogui is not None
            with contextlib.suppress(self._pyautogui.FailSafeException):
                self._pyautogui.mouseUp(button="left")

    def sol_tik(self) -> None:
        if self._windows_mi:
            self._user32.mouse_event(self._MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            # Windows UI bileşenlerinin tıklamayı kaçırmaması için kısa basış süresi (15 ms)
            time.sleep(0.015)
            self._user32.mouse_event(self._MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        elif self._darwin_mi and self._quartz is not None:
            sx, sy = self.imlec_konumu()
            self._quartz_fare_olayi(self._quartz.kCGEventLeftMouseDown, sx, sy)
            time.sleep(0.012)
            self._quartz_fare_olayi(self._quartz.kCGEventLeftMouseUp, sx, sy)
        else:
            assert self._pyautogui is not None
            with contextlib.suppress(self._pyautogui.FailSafeException):
                self._pyautogui.click()

    def kaydir(self, miktar: int) -> None:
        """Dikey sayfa kaydırma (pozitif = yukarı, negatif = aşağı)."""
        if miktar == 0:
            return
        if self._windows_mi:
            self._user32.mouse_event(self._MOUSEEVENTF_WHEEL, 0, 0, int(miktar), 0)
        elif self._darwin_mi and self._quartz is not None:
            piksel = int(round(miktar / 8.0))
            if piksel == 0:
                piksel = 1 if miktar > 0 else -1
            olay = self._quartz.CGEventCreateScrollWheelEvent(
                None, self._quartz.kCGScrollEventUnitPixel, 1, piksel
            )
            if olay is not None:
                self._quartz.CGEventPost(self._quartz.kCGHIDEventTap, olay)
        else:
            assert self._pyautogui is not None
            with contextlib.suppress(self._pyautogui.FailSafeException):
                self._pyautogui.scroll(int(miktar))
