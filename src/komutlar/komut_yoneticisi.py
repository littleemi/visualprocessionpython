from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any

from src.komutlar.durum_makinesi import JestDurumMakinesi
from src.komutlar.hareket_takibi import KaydirmaTakipci, SavurmaTakipci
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
    "hareketler": {
        "kaydirma_jesti": "baris",
        "kaydirma_hassasiyet": 0.25,
        "kaydirma_olu_bolge_px": 3.0,
        "kaydirma_ters_yon": False,
        "savurma_jesti": "uc_parmak",
        "savurma_esik_orani": 0.85,
        "savurma_pencere_sn": 0.35,
        "savurma_bekleme_sn": 0.8,
    },
    "eslemeler": {
        "orta_kistirma": "sag_tik",
        "yumruk": "medya_oynat_duraklat",
        "basparmak_yukari": "ses_ac",
        "basparmak_asagi": "ses_kis",
        "boynuz": "ekran_goruntusu",
        "savurma_sag": "sonraki_sekme",
        "savurma_sol": "onceki_sekme",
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
        self.savurma_jesti: str | None = hareketler.get("savurma_jesti", "uc_parmak")

        self.yurutucu = yurutucu or KomutYurutucu()
        self.durum_makinesi = durum_makinesi or JestDurumMakinesi(
            onay_karesi=int(genel.get("onay_karesi", 4)),
            bekleme_sn=float(genel.get("varsayilan_bekleme_sn", 0.8)),
            tekrar_bekleme_sn=float(genel.get("tekrar_bekleme_sn", 0.3)),
            tekrarli_jestler=self.ayarlar.get("tekrarli_jestler", []),
        )
        self.kaydirma = KaydirmaTakipci(
            hassasiyet=float(hareketler.get("kaydirma_hassasiyet", 0.25)),
            olu_bolge_px=float(hareketler.get("kaydirma_olu_bolge_px", 3.0)),
            ters_yon=bool(hareketler.get("kaydirma_ters_yon", False)),
        )
        self.savurma = SavurmaTakipci(
            esik_orani=float(hareketler.get("savurma_esik_orani", 0.85)),
            pencere_sn=float(hareketler.get("savurma_pencere_sn", 0.35)),
            bekleme_sn=float(hareketler.get("savurma_bekleme_sn", 0.8)),
        )

        self.son_jest: str | None = None
        self.son_komut: str | None = None
        self.son_komut_zamani: float = 0.0

    @property
    def imlec_kilitli_mi(self) -> bool:
        return (
            self.son_jest in self.eslemeler
            or (self.kaydirma_jesti is not None and self.son_jest == self.kaydirma_jesti)
            or (self.savurma_jesti is not None and self.son_jest == self.savurma_jesti)
        )

    def isle(self, koordinatlar: list[list[int]], simdi: float | None = None) -> str | None:
        if simdi is None:
            simdi = time.monotonic()

        jest = jest_tani(koordinatlar)
        self.son_jest = jest

        # Akıcı dikey kaydırma (ör. ✌️ baris)
        kaydirma_aktif = self.kaydirma_jesti is not None and jest == self.kaydirma_jesti
        kaydirma_adimi = self.kaydirma.guncelle(kaydirma_aktif, koordinatlar)
        if kaydirma_aktif:
            self.savurma.sifirla()
            self.durum_makinesi.sifirla()
            if kaydirma_adimi != 0:
                self.yurutucu.kaydir(kaydirma_adimi)
                komut_adi = "kaydir_yukari" if kaydirma_adimi > 0 else "kaydir_asagi"
                self.son_komut = komut_adi
                self.son_komut_zamani = simdi
                return komut_adi
            return None

        # Yatay hızlı savurma (ör. 3 parmak swipe)
        savurma_aktif = self.savurma_jesti is not None and jest == self.savurma_jesti
        savurma_yonu = self.savurma.guncelle(savurma_aktif, koordinatlar, simdi=simdi)
        if savurma_aktif:
            self.durum_makinesi.sifirla()
            if savurma_yonu and savurma_yonu in self.eslemeler:
                komut_adi = self.eslemeler[savurma_yonu]
                if self.yurutucu.calistir(komut_adi):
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
        self.savurma.sifirla()
        self.son_jest = None
