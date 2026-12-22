from __future__ import annotations

import copy
import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from src.komutlar.durum_makinesi import JestDurumMakinesi
from src.komutlar.hareket_takibi import KaydirmaTakipci
from src.komutlar.jest_tanima import jest_tani
from src.komutlar.komut_yurutucu import KomutYurutucu

VARSAYILAN_KOMUT_AYARLARI: dict[str, Any] = {
    "genel": {
        "aktif": True,
        "onay_karesi": 3,
        "kayip_toleransi": 1,
        "varsayilan_bekleme_sn": 0.7,
        "tekrar_bekleme_sn": 0.28,
    },
    "tekrarli_jestler": ["basparmak_yukari", "basparmak_asagi"],
    "hareketler": {
        "kaydirma_jesti": "baris",
        "kaydirma_hassasiyet": 0.85,
        "kaydirma_olu_bolge_px": 0.8,
        "kaydirma_ters_yon": False,
        "kaydirma_kayip_toleransi": 3,
    },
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
    for bolum in ("genel", "hareketler"):
        if bolum in yuklenen and isinstance(yuklenen[bolum], dict):
            ayarlar[bolum].update(yuklenen[bolum])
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
        hareketler = self.ayarlar.get("hareketler", {})
        self.eslemeler: dict[str, str] = dict(self.ayarlar.get("eslemeler", {}))

        self.kaydirma_jesti: str | None = hareketler.get("kaydirma_jesti", "baris")

        self.yurutucu = yurutucu or KomutYurutucu()
        self.durum_makinesi = durum_makinesi or JestDurumMakinesi(
            onay_karesi=int(genel.get("onay_karesi", 3)),
            bekleme_sn=float(genel.get("varsayilan_bekleme_sn", 0.7)),
            tekrar_bekleme_sn=float(genel.get("tekrar_bekleme_sn", 0.28)),
            tekrarli_jestler=self.ayarlar.get("tekrarli_jestler", []),
            kayip_toleransi=int(genel.get("kayip_toleransi", 1)),
        )
        self.kaydirma = KaydirmaTakipci(
            hassasiyet=float(hareketler.get("kaydirma_hassasiyet", 0.85)),
            olu_bolge_px=float(hareketler.get("kaydirma_olu_bolge_px", 0.8)),
            ters_yon=bool(hareketler.get("kaydirma_ters_yon", False)),
            kayip_toleransi=int(hareketler.get("kaydirma_kayip_toleransi", 3)),
        )

        self.son_jest: str | None = None
        self.son_komut: str | None = None
        self.son_komut_zamani: float = 0.0

    @property
    def imlec_kilitli_mi(self) -> bool:
        return self.son_jest in self.eslemeler or (
            self.kaydirma_jesti is not None and self.son_jest == self.kaydirma_jesti
        )

    def isle(
        self, koordinatlar: Sequence[Sequence[int | float]], simdi: float | None = None
    ) -> str | None:
        if simdi is None:
            simdi = time.monotonic()

        jest = jest_tani(koordinatlar)
        self.son_jest = jest

        # Akıcı dikey kaydırma (✌️ baris)
        kaydirma_aktif = self.kaydirma_jesti is not None and jest == self.kaydirma_jesti
        kaydirma_adimi = self.kaydirma.guncelle(kaydirma_aktif, koordinatlar)
        if kaydirma_aktif:
            self.durum_makinesi.sifirla()
            if kaydirma_adimi != 0:
                self.yurutucu.kaydir(kaydirma_adimi)
                komut_adi = "kaydir_yukari" if kaydirma_adimi > 0 else "kaydir_asagi"
                self.son_komut = komut_adi
                self.son_komut_zamani = simdi
                return komut_adi
            return None

        # Sabit el pozları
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
        self.kaydirma.sifirla()
        self.son_jest = None
