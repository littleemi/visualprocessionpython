from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any

from src.komutlar.durum_makinesi import JestDurumMakinesi
from src.komutlar.jest_tanima import jest_tani
from src.komutlar.komut_yurutucu import KomutYurutucu

VARSAYILAN_KOMUT_AYARLARI: dict[str, Any] = {
    "genel": {
        "aktif": True,
        "onay_karesi": 4,
        "varsayilan_bekleme_sn": 0.8,
        "tekrar_bekleme_sn": 0.3,
    },
    "tekrarli_jestler": ["basparmak_yukari", "basparmak_asagi"],
    "eslemeler": {
        "orta_kistirma": "sag_tik",
        "yumruk": "medya_oynat_duraklat",
        "basparmak_yukari": "ses_ac",
        "basparmak_asagi": "ses_kis",
        "boynuz": "ekran_goruntusu",
    },
}


def komut_ayari_yukle(yol: Path | str | None = None) -> dict[str, Any]:
    ayarlar = copy.deepcopy(VARSAYILAN_KOMUT_AYARLARI)
    if yol is None:
        yol = Path(__file__).resolve().parent.parent.parent / "configs" / "komutlar.json"
    else:
        yol = Path(yol)

    if not yol.exists():
        return ayarlar

    icerik = yol.read_text(encoding="utf-8").strip()
    if not icerik:
        return ayarlar

    yuklenen = json.loads(icerik)
    if "genel" in yuklenen and isinstance(yuklenen["genel"], dict):
        ayarlar["genel"].update(yuklenen["genel"])
    if "tekrarli_jestler" in yuklenen and isinstance(yuklenen["tekrarli_jestler"], list):
        ayarlar["tekrarli_jestler"] = yuklenen["tekrarli_jestler"]
    if "eslemeler" in yuklenen and isinstance(yuklenen["eslemeler"], dict):
        ayarlar["eslemeler"] = yuklenen["eslemeler"]
    return ayarlar


class KomutYoneticisi:
    def __init__(
        self,
        ayarlar: dict[str, Any] | None = None,
        yurutucu: KomutYurutucu | None = None,
        durum_makinesi: JestDurumMakinesi | None = None,
    ) -> None:
        self.ayarlar = ayarlar if ayarlar is not None else komut_ayari_yukle()
        genel = self.ayarlar.get("genel", {})
        self.eslemeler: dict[str, str] = dict(self.ayarlar.get("eslemeler", {}))

        self.yurutucu = yurutucu or KomutYurutucu()
        self.durum_makinesi = durum_makinesi or JestDurumMakinesi(
            onay_karesi=int(genel.get("onay_karesi", 4)),
            bekleme_sn=float(genel.get("varsayilan_bekleme_sn", 0.8)),
            tekrar_bekleme_sn=float(genel.get("tekrar_bekleme_sn", 0.3)),
            tekrarli_jestler=self.ayarlar.get("tekrarli_jestler", []),
        )

        self.son_jest: str | None = None
        self.son_komut: str | None = None
        self.son_komut_zamani: float = 0.0

    @property
    def imlec_kilitli_mi(self) -> bool:
        return self.son_jest in self.eslemeler

    def isle(self, koordinatlar: list[list[int]], simdi: float | None = None) -> str | None:
        if simdi is None:
            simdi = time.monotonic()

        jest = jest_tani(koordinatlar)
        self.son_jest = jest

        # Eşlemesi olmayan (ör. acik_el) jestleri durum makinesine nötr gibi ver
        aktif_jest = jest if jest in self.eslemeler else None
        tetiklenen = self.durum_makinesi.guncelle(aktif_jest, simdi=simdi)
        if tetiklenen is None:
            return None

        komut_adi = self.eslemeler[tetiklenen]
        if self.yurutucu.calistir(komut_adi):
            self.son_komut = komut_adi
            self.son_komut_zamani = simdi
            return komut_adi
        return None

    def sifirla(self) -> None:
        self.durum_makinesi.sifirla()
        self.son_jest = None
