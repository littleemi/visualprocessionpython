from __future__ import annotations

import math
from collections.abc import Sequence

# Yalnızca gezinme ve kullanım kolaylığı pozları ([bas, isaret, orta, yuzuk, serce])
GEZINME_HAREKET_ADLARI: dict[str, str] = {
    "01111": "4 Parmak (Kaydir)",
    "11111": "Acik Avuc",
}


def _mesafe(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def parmak_durumlari_bul(koordinatlar: Sequence[Sequence[int | float]]) -> str:
    """21 el ekleminden 5 bitlik parmak kodu üretir (1=açık, 0=kapalı).

    Sıra: baş, işaret, orta, yüzük, serçe.
    Bilek ve avuç içi referanslı uzaklık kullandığı için sağ/sol elde ve eğik açılarda çalışır.
    """
    if len(koordinatlar) < 21:
        return ""

    nokta = {int(p[0]): (float(p[1]), float(p[2])) for p in koordinatlar}
    bilek = nokta[0]
    serce_kok = nokta[17]

    # Baş parmak: uç (4) serçe kökünden (17) ekleme (3) göre belirgin uzaksa açık
    bas_acik = _mesafe(nokta[4], serce_kok) > _mesafe(nokta[3], serce_kok) * 1.12

    # Diğer 4 parmak: uç hem orta eklemden hem kök eklemden bileğe göre uzaksa açık
    parmak_uclu = [(8, 6, 5), (12, 10, 9), (16, 14, 13), (20, 18, 17)]
    digerleri = [
        _mesafe(nokta[uc], bilek) > _mesafe(nokta[eklem], bilek) * 1.10
        and _mesafe(nokta[uc], bilek) > _mesafe(nokta[kok], bilek) * 1.12
        for uc, eklem, kok in parmak_uclu
    ]

    return "".join("1" if acik else "0" for acik in [bas_acik, *digerleri])


def dinamik_durum_belirle(
    parmak_kodu: str,
    imlec_durdurma_kodu: str = "11111",
    kaydirma_kodu: str = "01111",
) -> str:
    """El pozisyonuna göre aktif gezinme durumunu seçer: 'kaydirma', 'duraklat' veya 'fare'.

    Yalnızca kasıtlı gezinme pozlarında (4 parmak kaydırma, açık avuç duraklatma)
    fare durur; yumruk ve diğer tüm doğal el pozlarında imleç kesintisiz ve donmadan akar.
    """
    if kaydirma_kodu and parmak_kodu == kaydirma_kodu:
        return "kaydirma"
    if imlec_durdurma_kodu and parmak_kodu == imlec_durdurma_kodu:
        return "duraklat"
    return "fare"


class DurumKararlilikFiltresi:
    """Tek 1-2 karelik parmak algılama sapmalarında durum geçişini engelleyerek stabilite sağlar."""

    def __init__(self, onay_karesi: int = 3, baslangic: str = "duraklat") -> None:
        self.onay_karesi = max(1, onay_karesi)
        self.mevcut = baslangic
        self._aday: str | None = None
        self._sayac = 0

    def guncelle(self, yeni_durum: str) -> str:
        if yeni_durum == self.mevcut:
            self._aday = None
            self._sayac = 0
            return self.mevcut

        # Fare moduna dönüş anlık olsun (gecikme/donma yapmaz), diğer modlara geçiş onaylı
        if yeni_durum == "fare":
            self.mevcut = "fare"
            self._aday = None
            self._sayac = 0
            return self.mevcut

        if yeni_durum == self._aday:
            self._sayac += 1
        else:
            self._aday = yeni_durum
            self._sayac = 1

        if self._sayac >= self.onay_karesi:
            self.mevcut = yeni_durum
            self._aday = None
            self._sayac = 0
        return self.mevcut

    def sifirla(self, durum: str = "duraklat") -> None:
        self.mevcut = durum
        self._aday = None
        self._sayac = 0
