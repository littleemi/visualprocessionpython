from __future__ import annotations

import math
from collections.abc import Sequence

PARMAK_EKLEMLERI = {
    "isaret": (8, 6, 5),
    "orta": (12, 10, 9),
    "yuzuk": (16, 14, 13),
    "serce": (20, 18, 17),
}


def _nokta(koordinatlar: Sequence[Sequence[int | float]], indeks: int) -> tuple[float, float]:
    return float(koordinatlar[indeks][1]), float(koordinatlar[indeks][2])


def _mesafe(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def _nokta_segment_mesafesi(
    p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]
) -> float:
    abx = b[0] - a[0]
    aby = b[1] - a[1]
    uzunluk_kare = abx * abx + aby * aby
    if uzunluk_kare <= 1e-12:
        return _mesafe(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby) / uzunluk_kare))
    return _mesafe(p, (a[0] + t * abx, a[1] + t * aby))


def _el_boyutu(koordinatlar: Sequence[Sequence[int | float]]) -> float:
    return _mesafe(_nokta(koordinatlar, 0), _nokta(koordinatlar, 9))


def parmak_durumlari(koordinatlar: Sequence[Sequence[int | float]]) -> dict[str, bool]:
    if len(koordinatlar) < 21:
        return {}

    bilek = _nokta(koordinatlar, 0)
    orta_koku = _nokta(koordinatlar, 9)
    serce_koku = _nokta(koordinatlar, 17)
    el_boyutu = _el_boyutu(koordinatlar)

    bas_uc = _nokta(koordinatlar, 4)
    bas_eklem = _nokta(koordinatlar, 3)
    bas_kok = _nokta(koordinatlar, 2)

    # Başparmak avuca katlandığı için serçe, bilek ve avuç merkezine göre mesafe daha kararlı
    bas_acik = (
        el_boyutu > 1e-6
        and _mesafe(bas_uc, orta_koku) > el_boyutu * 0.48
        and (
            _mesafe(bas_uc, serce_koku) > _mesafe(bas_eklem, serce_koku) * 1.05
            or _mesafe(bas_uc, bilek) > _mesafe(bas_kok, bilek) * 1.15
        )
    )

    durumlar: dict[str, bool] = {"basparmak": bas_acik}

    # Bileğe olan uzaklık kıyası, el biraz yatıkken bile (özellikle 👍/👎) doğru sonuç verir
    for ad, (uc, orta_eklem, kok) in PARMAK_EKLEMLERI.items():
        uc_mesafe = _mesafe(_nokta(koordinatlar, uc), bilek)
        eklem_mesafe = _mesafe(_nokta(koordinatlar, orta_eklem), bilek)
        kok_mesafe = _mesafe(_nokta(koordinatlar, kok), bilek)
        durumlar[ad] = uc_mesafe > eklem_mesafe * 1.10 and uc_mesafe > kok_mesafe * 1.12

    return durumlar


def jest_tani(koordinatlar: Sequence[Sequence[int | float]]) -> str | None:
    if len(koordinatlar) < 21:
        return None

    el_boyutu = _el_boyutu(koordinatlar)
    if el_boyutu <= 1e-6:
        return None

    durum = parmak_durumlari(koordinatlar)
    bas = durum["basparmak"]
    isaret = durum["isaret"]
    orta = durum["orta"]
    yuzuk = durum["yuzuk"]
    serce = durum["serce"]

    # Boynuz pozunda başparmak katlı orta parmağa değebildiği için orta_kistirma'dan önce bakılır
    if isaret and serce and not orta and not yuzuk:
        return "boynuz"

    # Orta + başparmak kıstırma (sağ tık); 1 parmak lazer dokunuşu (6..7 segmenti) ile karışmamalı
    bas_uc = _nokta(koordinatlar, 4)
    isaret_uc = _nokta(koordinatlar, 8)
    orta_uc = _nokta(koordinatlar, 12)
    orta_oran = _mesafe(bas_uc, orta_uc) / el_boyutu
    isaret_oran = _mesafe(bas_uc, isaret_uc) / el_boyutu
    govde_oran = (
        _nokta_segment_mesafesi(bas_uc, _nokta(koordinatlar, 6), _nokta(koordinatlar, 7))
        / el_boyutu
    )

    if (
        (isaret or yuzuk)
        and orta_oran < 0.38
        and isaret_oran > max(0.38, orta_oran * 1.35)
        and (yuzuk or serce or orta_oran < govde_oran * 0.85)
    ):
        return "orta_kistirma"

    if bas and isaret and orta and yuzuk and serce:
        return "acik_el"

    if not any(durum.values()):
        return "yumruk"

    if bas and not (isaret or orta or yuzuk or serce):
        bas_kok = _nokta(koordinatlar, 2)
        dx = bas_uc[0] - bas_kok[0]
        dy = bas_uc[1] - bas_kok[1]
        if abs(dy) > abs(dx) * 0.85 and abs(dy) > el_boyutu * 0.30:
            return "basparmak_yukari" if dy < 0 else "basparmak_asagi"
        return None

    if isaret and orta and not yuzuk and not serce:
        return "baris"

    return None


def _canli_test() -> None:
    import cv2

    from src.el_takibi import ElBulucu

    kamera = cv2.VideoCapture(0)
    if not kamera.isOpened():
        raise RuntimeError("Kamera açılamadı.")

    bulucu = ElBulucu()
    try:
        while True:
            ok, kare = kamera.read()
            if not ok:
                break

            kare = cv2.flip(kare, 1)
            bulucu.elleri_bul(kare, cizim_yap=True)
            koordinatlar = bulucu.pozisyon_bul(kare)

            durum = parmak_durumlari(koordinatlar)
            jest = jest_tani(koordinatlar)

            jest_metni = f"Jest: {jest or '-'}"
            cv2.putText(kare, jest_metni, (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)

            if durum:
                kisaltma = " ".join(f"{k[0].upper()}:{int(v)}" for k, v in durum.items())
                cv2.putText(
                    kare, kisaltma, (12, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 220, 0), 2
                )

            cv2.imshow("Jest Testi (cikis: q)", kare)
            if (cv2.waitKey(1) & 0xFF) == ord("q"):
                break
    finally:
        kamera.release()
        bulucu.kapat()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    _canli_test()
