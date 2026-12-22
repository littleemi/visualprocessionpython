from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path


# macOS donanım medya tuş kodları (IOKit/hidsystem/ev_keymap.h)
_NX_SES_AC = 0
_NX_SES_KIS = 1
_NX_SUSTUR = 7
_NX_OYNAT_DURAKLAT = 16


def _macos_medya_tusu(tus_kodu: int) -> None:
    import AppKit
    import Quartz

    for durum in (0xA, 0xB):
        olay = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            14,  # NSEventTypeSystemDefined
            (0, 0),
            durum << 8,
            0,
            0,
            0,
            8,
            (tus_kodu << 16) | (durum << 8),
            -1,
        )
        Quartz.CGEventPost(0, olay.CGEvent())


def _macos_ses_degistir(delta: int) -> None:
    betik = (
        f"set cur to output volume of (get volume settings)\n"
        f"set volume output volume (cur + {delta})"
    )
    subprocess.run(["osascript", "-e", betik], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def kisayol_coz(komut_adi: str, platform: str = sys.platform) -> list[str] | None:
    if not komut_adi.startswith("kisayol:"):
        return None
    ham = komut_adi.removeprefix("kisayol:").strip()
    if not ham:
        return None

    tuslar: list[str] = []
    for parca in ham.split("+"):
        tus = parca.strip().lower()
        if not tus:
            return None
        if tus in ("mod", "cmd"):
            tus = "command" if platform == "darwin" else "ctrl"
        tuslar.append(tus)
    return tuslar


class KomutYurutucu:
    def __init__(
        self,
        kuru_calistirma: bool = False,
        ekran_goruntusu_klasoru: Path | str | None = None,
    ) -> None:
        self.platform = sys.platform
        self.kuru_calistirma = kuru_calistirma
        self.gecmis: list[str] = []
        self._pyautogui = None

        if ekran_goruntusu_klasoru is None:
            self.ekran_goruntusu_klasoru = (
                Path(__file__).resolve().parent.parent.parent / "ekran_goruntuleri"
            )
        else:
            self.ekran_goruntusu_klasoru = Path(ekran_goruntusu_klasoru)

        self._aksiyonlar = {
            "sag_tik": self._sag_tik,
            "cift_tik": self._cift_tik,
            "kaydir_yukari": lambda: self.kaydir(5),
            "kaydir_asagi": lambda: self.kaydir(-5),
            "ses_ac": self._ses_ac,
            "ses_kis": self._ses_kis,
            "ses_kapat": self._ses_kapat,
            "medya_oynat_duraklat": self._medya_oynat_duraklat,
            "ekran_goruntusu": self._ekran_goruntusu,
            "sonraki_sekme": self._sonraki_sekme,
            "onceki_sekme": self._onceki_sekme,
        }

    def _gui(self):
        if self._pyautogui is None:
            import pyautogui

            pyautogui.PAUSE = 0
            self._pyautogui = pyautogui
        return self._pyautogui

    def desteklenen_komutlar(self) -> list[str]:
        return list(self._aksiyonlar.keys())

    def calistir(self, komut_adi: str) -> bool:
        aksiyon = self._aksiyonlar.get(komut_adi)
        if aksiyon is not None:
            self.gecmis.append(komut_adi)
            if not self.kuru_calistirma:
                aksiyon()
            return True

        tuslar = kisayol_coz(komut_adi, self.platform)
        if tuslar is None:
            return False

        self.gecmis.append(komut_adi)
        if not self.kuru_calistirma:
            if len(tuslar) == 1:
                self._gui().press(tuslar[0])
            else:
                self._gui().hotkey(*tuslar)
        return True

    def kaydir(self, miktar: int) -> None:
        if miktar == 0:
            return
        if self.kuru_calistirma:
            self.gecmis.append(f"kaydir:{miktar}")
            return
        self._gui().scroll(int(miktar))

    def _sag_tik(self) -> None:
        self._gui().rightClick()

    def _cift_tik(self) -> None:
        self._gui().doubleClick()

    def _ses_ac(self) -> None:
        if self.platform == "darwin":
            try:
                _macos_medya_tusu(_NX_SES_AC)
            except Exception:
                _macos_ses_degistir(8)
        else:
            self._gui().press("volumeup")

    def _ses_kis(self) -> None:
        if self.platform == "darwin":
            try:
                _macos_medya_tusu(_NX_SES_KIS)
            except Exception:
                _macos_ses_degistir(-8)
        else:
            self._gui().press("volumedown")

    def _ses_kapat(self) -> None:
        if self.platform == "darwin":
            try:
                _macos_medya_tusu(_NX_SUSTUR)
            except Exception:
                subprocess.run(
                    ["osascript", "-e", "set volume output muted (not (output muted of (get volume settings)))"],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        else:
            self._gui().press("volumemute")

    def _medya_oynat_duraklat(self) -> None:
        if self.platform == "darwin":
            _macos_medya_tusu(_NX_OYNAT_DURAKLAT)
        else:
            self._gui().press("playpause")

    def _ekran_goruntusu(self) -> None:
        self.ekran_goruntusu_klasoru.mkdir(parents=True, exist_ok=True)
        dosya_adi = f"ekran_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        hedef = self.ekran_goruntusu_klasoru / dosya_adi

        if self.platform == "darwin":
            subprocess.run(["screencapture", "-x", str(hedef)], check=False)
        else:
            self._gui().screenshot(str(hedef))

    def _sonraki_sekme(self) -> None:
        if self.platform == "darwin":
            self._gui().hotkey("command", "shift", "]")
        else:
            self._gui().hotkey("ctrl", "tab")

    def _onceki_sekme(self) -> None:
        if self.platform == "darwin":
            self._gui().hotkey("command", "shift", "[")
        else:
            self._gui().hotkey("ctrl", "shift", "tab")
