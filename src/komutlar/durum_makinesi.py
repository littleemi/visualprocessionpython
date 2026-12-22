from __future__ import annotations

import time
from collections.abc import Iterable


class JestDurumMakinesi:
    def __init__(
        self,
        onay_karesi: int = 3,
        bekleme_sn: float = 0.8,
        tekrar_bekleme_sn: float = 0.3,
        tekrarli_jestler: Iterable[str] = (),
        kayip_toleransi: int = 0,
    ) -> None:
        if onay_karesi < 1:
            raise ValueError("onay_karesi en az 1 olmalıdır.")
        self.onay_karesi = onay_karesi
        self.bekleme_sn = bekleme_sn
        self.tekrar_bekleme_sn = tekrar_bekleme_sn
        self.tekrarli_jestler = set(tekrarli_jestler)
        self.kayip_toleransi = max(0, kayip_toleransi)

        self._aday_jest: str | None = None
        self._sayac = 0
        self._kilitli_jest: str | None = None
        self._kayip_sayaci = 0
        self._son_tetik_zamani: dict[str, float] = {}

    def guncelle(self, jest: str | None, simdi: float | None = None) -> str | None:
        if simdi is None:
            simdi = time.monotonic()

        if jest is None:
            self._kayip_sayaci += 1
            if self._kayip_sayaci > self.kayip_toleransi:
                self._aday_jest = None
                self._sayac = 0
                self._kilitli_jest = None
            return None

        self._kayip_sayaci = 0

        if jest != self._aday_jest:
            self._aday_jest = jest
            self._sayac = 1
            if jest != self._kilitli_jest:
                self._kilitli_jest = None
        else:
            self._sayac += 1

        # Tek seferlik jestler (yumruk, sağ tık vb.) el bırakılmadan tekrar etmez
        if jest == self._kilitli_jest and jest not in self.tekrarli_jestler:
            return None

        if self._sayac < self.onay_karesi:
            return None

        son_zaman = self._son_tetik_zamani.get(jest)
        gerekli_bekleme = (
            self.tekrar_bekleme_sn if jest in self.tekrarli_jestler else self.bekleme_sn
        )
        if son_zaman is not None and (simdi - son_zaman) < gerekli_bekleme:
            return None

        self._son_tetik_zamani[jest] = simdi
        if jest not in self.tekrarli_jestler:
            self._kilitli_jest = jest
        return jest

    def sifirla(self) -> None:
        self._aday_jest = None
        self._sayac = 0
        self._kilitli_jest = None
        self._kayip_sayaci = 0
