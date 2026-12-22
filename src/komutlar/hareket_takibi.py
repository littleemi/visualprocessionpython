from __future__ import annotations

import math
from collections.abc import Sequence


class KaydirmaTakipci:
    """Belirli bir poz tutulurken elin dikey hareketinden akıcı scroll miktarı üretir."""

    def __init__(
        self,
        hassasiyet: float = 0.85,
        olu_bolge_px: float = 0.8,
        ters_yon: bool = False,
        filtre_alpha: float = 0.6,
        kayip_toleransi: int = 0,
    ) -> None:
        self.hassasiyet = hassasiyet
        self.olu_bolge_px = olu_bolge_px
        self.ters_yon = ters_yon
        self.filtre_alpha = max(0.1, min(1.0, filtre_alpha))
        self.kayip_toleransi = max(0, kayip_toleransi)
        self._filtre_y: float | None = None
        self._onceki_y: float | None = None
        self._biriken = 0.0
        self._kayip_sayaci = 0

    def guncelle(self, aktif: bool, koordinatlar: Sequence[Sequence[int | float]]) -> int:
        if not aktif or len(koordinatlar) < 10:
            self._kayip_sayaci += 1
            if self._kayip_sayaci > self.kayip_toleransi:
                self.sifirla()
            return 0

        self._kayip_sayaci = 0
        y = float(koordinatlar[9][2])
        self._filtre_y = (
            y
            if self._filtre_y is None
            else self._filtre_y + self.filtre_alpha * (y - self._filtre_y)
        )
        if self._onceki_y is None:
            self._onceki_y = self._filtre_y
            return 0

        dy = self._filtre_y - self._onceki_y
        self._onceki_y = self._filtre_y

        if abs(dy) < self.olu_bolge_px:
            return 0

        # El yukarı giderken dy < 0 olur; varsayılan olarak yukarı scroll pozitif üretir
        yon = 1.0 if self.ters_yon else -1.0
        etkili_dy = math.copysign(abs(dy) - self.olu_bolge_px, dy)
        self._biriken += yon * etkili_dy * self.hassasiyet

        adim = int(self._biriken)
        if adim != 0:
            self._biriken -= adim
        return adim

    def sifirla(self) -> None:
        self._filtre_y = None
        self._onceki_y = None
        self._biriken = 0.0
        self._kayip_sayaci = 0
