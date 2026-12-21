from __future__ import annotations

import contextlib
import copy
import ctypes
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

VARSAYILAN_AYARLAR: dict[str, Any] = {
    "kamera": {
        "cihaz_indeksi": 0,
        "genislik": 640,
        "yukseklik": 360,
        "cizim_goster": True,
        "baslangic_modu": "komut",
    },
    "el_takibi": {
        "max_el_sayisi": 1,
        "model_karmasikligi": 0,
        "min_tespit_guveni": 0.6,
        "min_takip_guveni": 0.55,
    },
    "fare_kontrol": {
        "kontrol_tipi": "goreli",
        "imlec_noktasi": 9,
        "cerceve_payi_x": 60,
        "cerceve_payi_y": 40,
        "min_yumusatma": 0.18,
        "max_yumusatma": 0.6,
        "hiz_esigi_px": 80.0,
        "olu_bolge_px": 2.0,
        "goreli_hassasiyet_yavas": 1.8,
        "goreli_hassasiyet_hizli": 3.8,
        "goreli_hiz_esigi_px": 18.0,
        "tiklama_basla_orani": 0.33,
        "tiklama_birak_orani": 0.44,
        "tiklama_sabitleme_orani": 0.41,
        "tiklama_onay_karesi": 2,
        "el_kayip_tolerans_karesi": 5,
        "failsafe": True,
    },
    "komutlar": {
        "tutma_suresi_sn": 0.9,
        "bekleme_suresi_sn": 3.0,
        "mod_gecis_kodu": "00000",
        "mod_gecis_suresi_sn": 1.2,
        "eslesmeler": {
            "01100": {
                "ad": "YouTube",
                "tur": "url",
                "hedef": "https://www.youtube.com",
            },
            "01110": {
                "ad": "Spotify Web",
                "tur": "url",
                "hedef": "https://open.spotify.com",
            },
            "01001": {
                "ad": "Hesap Makinesi",
                "tur": "uygulama",
                "hedef": "calc.exe",
            },
            "10001": {
                "ad": "Not Defteri",
                "tur": "uygulama",
                "hedef": "notepad.exe",
            },
        },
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


def goreli_imlec_guncelle(
    el_x: float,
    el_y: float,
    onceki_el_x: float | None,
    onceki_el_y: float | None,
    mevcut_fare_x: float,
    mevcut_fare_y: float,
    ekran_genislik: int,
    ekran_yukseklik: int,
    hassasiyet_yavas: float = 1.8,
    hassasiyet_hizli: float = 3.8,
    hiz_esigi_px: float = 18.0,
    olu_bolge_px: float = 2.0,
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


def kistirma_orani_hesapla(koordinatlar: list[list[int]]) -> tuple[float, float]:
    """Baş parmak (4) ve işaret parmağı (8) mesafesini avuç içi boyutuna oranlar.

    Dönüş: (ham_parmak_mesafesi, normalize_oran)
    """
    if len(koordinatlar) < 10:
        return 0.0, 1.0

    bilek = (koordinatlar[0][1], koordinatlar[0][2])
    bas_parmak = (koordinatlar[4][1], koordinatlar[4][2])
    isaret_parmak = (koordinatlar[8][1], koordinatlar[8][2])
    orta_kok = (koordinatlar[9][1], koordinatlar[9][2])

    el_boyutu = noktalar_arasi_mesafe(bilek, orta_kok)
    parmak_mesafesi = noktalar_arasi_mesafe(bas_parmak, isaret_parmak)

    if el_boyutu <= 1e-6:
        return parmak_mesafesi, 1.0

    return parmak_mesafesi, parmak_mesafesi / el_boyutu


class TiklamaDurumMakinesi:
    """Histerezis ve ardışık kare onaylı kıstırma tıklaması; tek karelik gürültüleri eler."""

    def __init__(
        self,
        basla_orani: float = 0.33,
        birak_orani: float = 0.44,
        onay_karesi: int = 2,
    ) -> None:
        if basla_orani >= birak_orani:
            raise ValueError("basla_orani, birak_orani değerinden küçük olmalıdır.")
        if onay_karesi < 1:
            raise ValueError("onay_karesi en az 1 olmalıdır.")
        self.basla_orani = basla_orani
        self.birak_orani = birak_orani
        self.onay_karesi = onay_karesi
        self.basili = False
        self._ardisik_sayac = 0

    def guncelle(self, oran: float) -> bool:
        """Yeni kıstırma oranıyla durumu günceller; onaylanan tıklama anında True döndürür."""
        if not self.basili:
            if oran < self.basla_orani:
                self._ardisik_sayac += 1
                if self._ardisik_sayac >= self.onay_karesi:
                    self.basili = True
                    self._ardisik_sayac = 0
                    return True
            else:
                self._ardisik_sayac = 0
            return False

        if oran > self.birak_orani:
            self.basili = False
            self._ardisik_sayac = 0
        return False

    def sifirla(self) -> None:
        self.basili = False
        self._ardisik_sayac = 0


class SistemFaresi:
    """Windows'ta doğrudan Win32 API (sıfır gecikme), diğer sistemlerde PyAutoGUI kullanır."""

    _MOUSEEVENTF_LEFTDOWN = 0x0002
    _MOUSEEVENTF_LEFTUP = 0x0004

    def __init__(self, failsafe: bool = True) -> None:
        self._windows_mi = sys.platform == "win32"
        self._son_x: int | None = None
        self._son_y: int | None = None
        if self._windows_mi:
            self._user32 = ctypes.windll.user32
            # Yüksek DPI ekranlarda doğru çözünürlük için DPI farkındalığı
            with contextlib.suppress(Exception):
                self._user32.SetProcessDPIAware()
        else:
            import pyautogui

            pyautogui.PAUSE = 0
            pyautogui.FAILSAFE = failsafe
            self._pyautogui = pyautogui

    def ekran_boyutu(self) -> tuple[int, int]:
        if self._windows_mi:
            return int(self._user32.GetSystemMetrics(0)), int(self._user32.GetSystemMetrics(1))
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
        pos = self._pyautogui.position()
        return float(pos.x), float(pos.y)

    def tasi(self, x: float, y: float) -> None:
        ix, iy = int(round(x)), int(round(y))
        if ix == self._son_x and iy == self._son_y:
            return
        self._son_x, self._son_y = ix, iy
        if self._windows_mi:
            self._user32.SetCursorPos(ix, iy)
        else:
            self._pyautogui.moveTo(ix, iy)

    def sol_tik(self) -> None:
        if self._windows_mi:
            self._user32.mouse_event(self._MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            self._user32.mouse_event(self._MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        else:
            self._pyautogui.click()
