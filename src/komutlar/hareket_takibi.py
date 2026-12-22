from __future__ import annotations

import math
import time
from collections import deque


def _el_boyutu(koordinatlar: list[list[int]]) -> float:
    x0, y0 = koordinatlar[0][1], koordinatlar[0][2]
    x9, y9 = koordinatlar[9][1], koordinatlar[9][2]
    return math.hypot(x9 - x0, y9 - y0)


class KaydirmaTakipci:
    """Belirli bir poz tutulurken elin dikey hareketinden akıcı scroll miktarı üretir."""

    def __init__(
        self,
        hassasiyet: float = 0.25,
        olu_bolge_px: float = 3.0,
        ters_yon: bool = False,
    ) -> None:
        self.hassasiyet = hassasiyet
        self.olu_bolge_px = olu_bolge_px
        self.ters_yon = ters_yon
        self._onceki_y: float | None = None
        self._biriken = 0.0

    def guncelle(self, aktif: bool, koordinatlar: list[list[int]]) -> int:
        if not aktif or len(koordinatlar) < 10:
            self.sifirla()
            return 0

        y = float(koordinatlar[9][2])
        if self._onceki_y is None:
            self._onceki_y = y
            return 0

        dy = y - self._onceki_y
        self._onceki_y = y

        if abs(dy) < self.olu_bolge_px:
            return 0

        # El yukarı giderken dy < 0 olur; varsayılan olarak yukarı scroll pozitif üretir
        yon = 1.0 if self.ters_yon else -1.0
        self._biriken += yon * dy * self.hassasiyet

        adim = int(self._biriken)
        if adim != 0:
            self._biriken -= adim
        return adim

    def sifirla(self) -> None:
        self._onceki_y = None
        self._biriken = 0.0


class SavurmaTakipci:
    """Kısa zaman penceresindeki hızlı yatay el hareketlerini (swipe) yakalar."""

    def __init__(
        self,
        esik_orani: float = 0.85,
        pencere_sn: float = 0.35,
        bekleme_sn: float = 0.8,
    ) -> None:
        self.esik_orani = esik_orani
        self.pencere_sn = pencere_sn
        self.bekleme_sn = bekleme_sn
        self._gecmis: deque[tuple[float, float]] = deque()
        self._son_tetik: float | None = None

    def guncelle(
        self,
        aktif: bool,
        koordinatlar: list[list[int]],
        simdi: float | None = None,
    ) -> str | None:
        if simdi is None:
            simdi = time.monotonic()

        if not aktif or len(koordinatlar) < 10:
            self._gecmis.clear()
            return None

        if self._son_tetik is not None and (simdi - self._son_tetik) < self.bekleme_sn:
            self._gecmis.clear()
            return None

        el_boyutu = _el_boyutu(koordinatlar)
        if el_boyutu <= 1e-6:
            return None

        x = float(koordinatlar[9][1])
        self._gecmis.append((simdi, x))

        while self._gecmis and (simdi - self._gecmis[0][0]) > self.pencere_sn:
            self._gecmis.popleft()

        if len(self._gecmis) < 2:
            return None

        dx = x - self._gecmis[0][1]
        if abs(dx) >= el_boyutu * self.esik_orani:
            self._son_tetik = simdi
            self._gecmis.clear()
            return "savurma_sag" if dx > 0 else "savurma_sol"

        return None

    def sifirla(self) -> None:
        self._gecmis.clear()
