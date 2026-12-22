from __future__ import annotations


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
