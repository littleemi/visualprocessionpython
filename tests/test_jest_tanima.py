import unittest

from src.komutlar.jest_tanima import jest_tani, parmak_durumlari


def el_olustur(
    bas: str = "kapali",
    isaret: bool = False,
    orta: bool = False,
    yuzuk: bool = False,
    serce: bool = False,
) -> list[list[int]]:
    """Testler için dik duran basit bir 21 noktalı el modeli üretir."""
    noktalar = [[i, 200, 250] for i in range(21)]
    noktalar[0] = [0, 200, 300]  # bilek
    noktalar[5] = [5, 170, 205]  # işaret kökü
    noktalar[9] = [9, 200, 200]  # orta kök (el boyutu = 100)
    noktalar[13] = [13, 225, 208]  # yüzük kökü
    noktalar[17] = [17, 245, 220]  # serçe kökü

    # Başparmak
    noktalar[1] = [1, 165, 275]
    noktalar[2] = [2, 145, 250]
    if bas == "acik":
        noktalar[3] = [3, 125, 225]
        noktalar[4] = [4, 100, 205]
    elif bas == "yukari":
        noktalar[3] = [3, 145, 215]
        noktalar[4] = [4, 145, 175]
    elif bas == "asagi":
        noktalar[3] = [3, 145, 285]
        noktalar[4] = [4, 145, 325]
    else:
        noktalar[3] = [3, 175, 235]
        noktalar[4] = [4, 198, 228]

    parmaklar = [
        (isaret, 5, 6, 7, 8, 170),
        (orta, 9, 10, 11, 12, 200),
        (yuzuk, 13, 14, 15, 16, 225),
        (serce, 17, 18, 19, 20, 245),
    ]
    for acik, _mcp, pip, dip, _tip, x in parmaklar:
        if acik:
            noktalar[pip] = [pip, x, 165]
            noktalar[dip] = [dip, x, 135]
            noktalar[_tip] = [_tip, x, 105]
        else:
            noktalar[pip] = [pip, x, 185]
            noktalar[dip] = [dip, x, 215]
            noktalar[_tip] = [_tip, x, 235]

    return noktalar


class JestTanimaTestleri(unittest.TestCase):
    def test_eksik_koordinat_bos_doner(self) -> None:
        self.assertEqual(parmak_durumlari([]), {})
        self.assertIsNone(jest_tani([[0, 10, 10]]))

    def test_acik_el_ve_yumruk(self) -> None:
        acik = el_olustur(bas="acik", isaret=True, orta=True, yuzuk=True, serce=True)
        self.assertEqual(jest_tani(acik), "acik_el")
        self.assertTrue(all(parmak_durumlari(acik).values()))

        yumruk = el_olustur()
        self.assertEqual(jest_tani(yumruk), "yumruk")
        self.assertFalse(any(parmak_durumlari(yumruk).values()))

    def test_baris_ve_boynuz(self) -> None:
        self.assertEqual(jest_tani(el_olustur(isaret=True, orta=True)), "baris")
        self.assertEqual(jest_tani(el_olustur(bas="acik", isaret=True, orta=True)), "baris")
        self.assertEqual(jest_tani(el_olustur(isaret=True, serce=True)), "boynuz")
        self.assertEqual(jest_tani(el_olustur(bas="acik", isaret=True, serce=True)), "boynuz")

    def test_basparmak_yukari_ve_asagi(self) -> None:
        self.assertEqual(jest_tani(el_olustur(bas="yukari")), "basparmak_yukari")
        self.assertEqual(jest_tani(el_olustur(bas="asagi")), "basparmak_asagi")

    def test_orta_parmak_kistirma_sol_tikla_karismaz(self) -> None:
        # İşaret açık, başparmak + orta parmak birbirine değiyor -> orta_kistirma
        sag_tik = el_olustur(isaret=True, orta=False, yuzuk=True, serce=True)
        sag_tik[4] = [4, 195, 200]
        sag_tik[12] = [12, 205, 202]
        self.assertEqual(jest_tani(sag_tik), "orta_kistirma")

        # Sol tık kıstırması (başparmak + işaret yakın) -> orta_kistirma olmamalı
        sol_tik = el_olustur(isaret=True, orta=True, yuzuk=True, serce=True)
        sol_tik[4] = [4, 175, 115]
        sol_tik[8] = [8, 170, 105]
        self.assertNotEqual(jest_tani(sol_tik), "orta_kistirma")

        # İşaret hafif bükülü olsa da yüzük + serçe açıkken orta kıstırma tanınmalı
        bukulu_sag_tik = el_olustur(isaret=False, orta=False, yuzuk=True, serce=True)
        bukulu_sag_tik[4] = [4, 195, 200]
        bukulu_sag_tik[12] = [12, 205, 202]
        self.assertEqual(jest_tani(bukulu_sag_tik), "orta_kistirma")

        # Tek parmak işaret ederken başparmağın işaret gövdesine (6) dokunması sağ tık olmamalı
        govde_tik = el_olustur(isaret=True, orta=False, yuzuk=False, serce=False)
        govde_tik[4] = [4, govde_tik[6][1], govde_tik[6][2]]
        self.assertNotEqual(jest_tani(govde_tik), "orta_kistirma")


if __name__ == "__main__":
    unittest.main()
