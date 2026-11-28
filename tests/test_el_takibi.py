import unittest

import numpy as np

from src.el_takibi import ElBulucu


class ElTakibiTestleri(unittest.TestCase):
    def test_pozisyon_bul_sonuc_yokken_bos_doner(self) -> None:
        bulucu = ElBulucu()
        try:
            bos_kare = np.zeros((480, 640, 3), dtype=np.uint8)
            self.assertEqual(bulucu.pozisyon_bul(bos_kare), [])
            self.assertEqual(bulucu.pozisyon_bul(bos_kare, el_no=-1), [])
        finally:
            bulucu.kapat()


if __name__ == "__main__":
    unittest.main()
