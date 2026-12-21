from __future__ import annotations

import cv2
import mediapipe as mp
import numpy as np


class ElBulucu:
    """MediaPipe Hands kullanarak kamera karelerinden el eklem noktalarını tespit eder."""

    def __init__(
        self,
        statik_resim_mi: bool = False,
        max_el_sayisi: int = 1,
        model_karmasikligi: int = 0,
        min_tespit_guveni: float = 0.6,
        min_takip_guveni: float = 0.5,
    ) -> None:
        self.mp_eller = mp.solutions.hands
        self.eller = self.mp_eller.Hands(
            static_image_mode=statik_resim_mi,
            max_num_hands=max_el_sayisi,
            model_complexity=model_karmasikligi,
            min_detection_confidence=min_tespit_guveni,
            min_tracking_confidence=min_takip_guveni,
        )
        self.mp_cizim = mp.solutions.drawing_utils
        self.sonuclar = None

    def elleri_bul(
        self,
        kare: np.ndarray,
        cizim_yap: bool = True,
        islem_genislik: int = 384,
    ) -> np.ndarray:
        """Karedeki elleri tespit eder; yüksek FPS için işlemi küçük 16:9 kopyada yapar."""
        h, w, _ = kare.shape
        if 0 < islem_genislik < w:
            islem_yukseklik = max(1, int(round(h * (islem_genislik / w))))
            kucuk_kare = cv2.resize(
                kare, (islem_genislik, islem_yukseklik), interpolation=cv2.INTER_LINEAR
            )
            resim_rgb = cv2.cvtColor(kucuk_kare, cv2.COLOR_BGR2RGB)
        else:
            resim_rgb = cv2.cvtColor(kare, cv2.COLOR_BGR2RGB)

        resim_rgb.flags.writeable = False
        self.sonuclar = self.eller.process(resim_rgb)

        if self.sonuclar.multi_hand_landmarks and cizim_yap:
            self.elleri_ciz(kare)
        return kare

    def elleri_ciz(self, kare: np.ndarray) -> None:
        """Son tespit edilen el iskeletini kare üzerine çizer (imleç güncellendikten sonra)."""
        if self.sonuclar is not None and self.sonuclar.multi_hand_landmarks:
            for el_baglantilari in self.sonuclar.multi_hand_landmarks:
                self.mp_cizim.draw_landmarks(kare, el_baglantilari, self.mp_eller.HAND_CONNECTIONS)

    def pozisyon_bul(self, kare: np.ndarray, el_no: int = 0) -> list[list[int]]:
        """Seçili elin 21 eklem noktasını [id, x, y] piksel koordinatları olarak döndürür."""
        if (
            self.sonuclar is None
            or not self.sonuclar.multi_hand_landmarks
            or el_no < 0
            or el_no >= len(self.sonuclar.multi_hand_landmarks)
        ):
            return []

        secili_el = self.sonuclar.multi_hand_landmarks[el_no]
        h, w, _ = kare.shape
        return [[idx, int(lm.x * w), int(lm.y * h)] for idx, lm in enumerate(secili_el.landmark)]

    def pozisyon_bul_hassas(
        self, kare: np.ndarray, el_no: int = 0
    ) -> list[tuple[int, float, float]]:
        """Seçili elin 21 eklem noktasını alt-piksel (float) koordinatlarla döndürür."""
        if (
            self.sonuclar is None
            or not self.sonuclar.multi_hand_landmarks
            or el_no < 0
            or el_no >= len(self.sonuclar.multi_hand_landmarks)
        ):
            return []

        secili_el = self.sonuclar.multi_hand_landmarks[el_no]
        h, w, _ = kare.shape
        return [(idx, lm.x * w, lm.y * h) for idx, lm in enumerate(secili_el.landmark)]

    def kapat(self) -> None:
        """MediaPipe kaynaklarını serbest bırakır."""
        self.eller.close()
