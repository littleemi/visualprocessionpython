from __future__ import annotations

import math
import subprocess
import webbrowser
from dataclasses import dataclass
from typing import Any

# Parmak kodu -> insan okunabilir hareket adı ([bas, isaret, orta, yuzuk, serce])
HAREKET_ADLARI: dict[str, str] = {
    "01100": "Baris (2 Parmak)",
    "01110": "3 Parmak",
    "01001": "Rock",
    "10001": "Telefon",
    "11111": "Acik Avuc",
    "00000": "Yumruk",
}


def _mesafe(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def parmak_durumlari_bul(koordinatlar: list[list[int]]) -> str:
    """21 el ekleminden 5 bitlik parmak kodu üretir (1=açık, 0=kapalı).

    Sıra: baş, işaret, orta, yüzük, serçe.
    Bilek ve avuç içi referanslı uzaklık kullandığı için sağ/sol elde ve eğik açılarda çalışır.
    """
    if len(koordinatlar) < 21:
        return ""

    nokta = {p[0]: (float(p[1]), float(p[2])) for p in koordinatlar}
    bilek = nokta[0]
    serce_kok = nokta[17]

    # Baş parmak: uç (4) serçe kökünden (17) ekleme (3) göre belirgin uzaksa açık
    bas_acik = _mesafe(nokta[4], serce_kok) > _mesafe(nokta[3], serce_kok) * 1.15

    # Diğer 4 parmak: uç bilekten orta ekleme göre belirgin uzaksa açık
    parmak_ciftleri = [(8, 6), (12, 10), (16, 14), (20, 18)]
    digerleri = [
        _mesafe(nokta[uc], bilek) > _mesafe(nokta[eklem], bilek) * 1.15
        for uc, eklem in parmak_ciftleri
    ]

    return "".join("1" if acik else "0" for acik in [bas_acik, *digerleri])


@dataclass
class KomutDurumu:
    kod: str
    hareket_adi: str
    komut_adi: str
    ilerleme: float  # 0.0 - 1.0 arası dolma oranı
    tetiklendi: bool
    beklemede: bool
    hedef_komut: dict[str, Any] | None = None


class KomutYoneticisi:
    """Belirli bir el hareketi sabit süre tutulduğunda güvenli şekilde komut tetikler."""

    def __init__(
        self,
        eslesmeler: dict[str, dict[str, Any]],
        tutma_suresi_sn: float = 0.9,
        bekleme_suresi_sn: float = 3.0,
    ) -> None:
        self.eslesmeler = eslesmeler
        self.tutma_suresi_sn = max(0.1, float(tutma_suresi_sn))
        self.bekleme_suresi_sn = max(0.0, float(bekleme_suresi_sn))
        self._aktif_kod: str | None = None
        self._baslangic_zamani: float | None = None
        self._son_tetik_zamani: float = -1e9
        self._son_acilan_ad: str = ""

    @property
    def son_acilan_ad(self) -> str:
        return self._son_acilan_ad

    def guncelle(self, kod: str, simdi: float) -> KomutDurumu:
        """Güncel parmak kodu ve zaman damgası ile tutma/tetikleme durumunu hesaplar."""
        if (simdi - self._son_tetik_zamani) < self.bekleme_suresi_sn:
            self._aktif_kod = None
            self._baslangic_zamani = None
            return KomutDurumu(
                kod=kod,
                hareket_adi=HAREKET_ADLARI.get(kod, kod),
                komut_adi=self._son_acilan_ad,
                ilerleme=0.0,
                tetiklendi=False,
                beklemede=True,
            )

        komut = self.eslesmeler.get(kod)
        if komut is None:
            self._aktif_kod = None
            self._baslangic_zamani = None
            return KomutDurumu(
                kod=kod,
                hareket_adi=HAREKET_ADLARI.get(kod, ""),
                komut_adi="",
                ilerleme=0.0,
                tetiklendi=False,
                beklemede=False,
            )

        if kod != self._aktif_kod or self._baslangic_zamani is None:
            self._aktif_kod = kod
            self._baslangic_zamani = simdi

        gecen = max(0.0, simdi - self._baslangic_zamani)
        ilerleme = min(1.0, gecen / self.tutma_suresi_sn)
        komut_adi = str(komut.get("ad", kod))

        if ilerleme >= 1.0:
            self._son_tetik_zamani = simdi
            self._son_acilan_ad = komut_adi
            self._aktif_kod = None
            self._baslangic_zamani = None
            return KomutDurumu(
                kod=kod,
                hareket_adi=HAREKET_ADLARI.get(kod, kod),
                komut_adi=komut_adi,
                ilerleme=1.0,
                tetiklendi=True,
                beklemede=False,
                hedef_komut=komut,
            )

        return KomutDurumu(
            kod=kod,
            hareket_adi=HAREKET_ADLARI.get(kod, kod),
            komut_adi=komut_adi,
            ilerleme=ilerleme,
            tetiklendi=False,
            beklemede=False,
        )

    def sifirla(self) -> None:
        self._aktif_kod = None
        self._baslangic_zamani = None


def komutu_calistir(komut: dict[str, Any]) -> bool:
    """Sadece izinli eylem türlerini (url / uygulama) shell=False güvenliğiyle çalıştırır."""
    tur = str(komut.get("tur", "")).lower().strip()
    hedef = str(komut.get("hedef", "")).strip()
    if not hedef:
        return False

    if tur == "url":
        if not (hedef.startswith("https://") or hedef.startswith("http://")):
            return False
        webbrowser.open(hedef)
        return True

    if tur == "uygulama":
        # Güvenlik: shell=False ile sadece program adı/yolu çalıştırılır
        subprocess.Popen([hedef], shell=False)
        return True

    return False
