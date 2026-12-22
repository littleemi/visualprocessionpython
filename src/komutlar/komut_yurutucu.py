from __future__ import annotations

import contextlib
import subprocess
import sys
import time
import warnings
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
        olay_uret = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_  # noqa: E501
        olay = olay_uret(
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
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            cg_olay = olay.CGEvent()
        Quartz.CGEventPost(0, cg_olay)


def _macos_ses_degistir(delta: int) -> None:
    betik = (
        f"set cur to output volume of (get volume settings)\n"
        f"set volume output volume (cur + {delta})"
    )
    subprocess.run(
        ["osascript", "-e", betik],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def macos_erisilebilirlik_izni_var_mi() -> bool:
    if sys.platform != "darwin":
        return True
    try:
        from ctypes import c_bool, cdll

        app = cdll.LoadLibrary(
            "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
        )
        app.AXIsProcessTrusted.restype = c_bool
        return bool(app.AXIsProcessTrusted())
    except Exception:
        return True


def _macos_kisayol(tuslar: list[str]) -> bool:
    """macOS'ta modifier bas-tut + CGEventSetFlags sırasıyla gerçek kısayol gönderir."""
    import Quartz
    from pyautogui._pyautogui_osx import keyboardMapping

    modifier_bilgi = {
        "command": (55, Quartz.kCGEventFlagMaskCommand),
        "cmd": (55, Quartz.kCGEventFlagMaskCommand),
        "ctrl": (59, Quartz.kCGEventFlagMaskControl),
        "control": (59, Quartz.kCGEventFlagMaskControl),
        "shift": (56, Quartz.kCGEventFlagMaskShift),
        "alt": (58, Quartz.kCGEventFlagMaskAlternate),
        "option": (58, Quartz.kCGEventFlagMaskAlternate),
    }

    bayrak = 0
    modifier_kodlari: list[int] = []
    ana_tuslar: list[int] = []
    for tus in tuslar:
        if tus in modifier_bilgi:
            kod, maske = modifier_bilgi[tus]
            bayrak |= maske
            if kod not in modifier_kodlari:
                modifier_kodlari.append(kod)
        else:
            kod = keyboardMapping.get(tus)
            if kod is None:
                return False
            ana_tuslar.append(kod)

    if not ana_tuslar:
        return False

    kaynak = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
    tap = Quartz.kCGSessionEventTap

    for mod_kod in modifier_kodlari:
        ev = Quartz.CGEventCreateKeyboardEvent(kaynak, mod_kod, True)
        Quartz.CGEventSetFlags(ev, bayrak)
        Quartz.CGEventPost(tap, ev)
    if modifier_kodlari:
        time.sleep(0.015)

    for kod in ana_tuslar:
        bas = Quartz.CGEventCreateKeyboardEvent(kaynak, kod, True)
        birak = Quartz.CGEventCreateKeyboardEvent(kaynak, kod, False)
        if bayrak:
            Quartz.CGEventSetFlags(bas, bayrak)
            Quartz.CGEventSetFlags(birak, bayrak)
        Quartz.CGEventPost(tap, bas)
        time.sleep(0.015)
        Quartz.CGEventPost(tap, birak)
        time.sleep(0.015)

    for mod_kod in reversed(modifier_kodlari):
        ev = Quartz.CGEventCreateKeyboardEvent(kaynak, mod_kod, False)
        Quartz.CGEventSetFlags(ev, 0)
        Quartz.CGEventPost(tap, ev)
    return True


def _macos_sag_tik() -> bool:
    """macOS'ta mevcut imleç konumuna doğrudan Quartz sağ tık olayı gönderir."""
    import Quartz

    kaynak = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
    konum_olayi = Quartz.CGEventCreate(None)
    if konum_olayi is None:
        return False
    konum = Quartz.CGEventGetLocation(konum_olayi)
    tap = Quartz.kCGSessionEventTap

    bas = Quartz.CGEventCreateMouseEvent(
        kaynak, Quartz.kCGEventRightMouseDown, konum, Quartz.kCGMouseButtonRight
    )
    birak = Quartz.CGEventCreateMouseEvent(
        kaynak, Quartz.kCGEventRightMouseUp, konum, Quartz.kCGMouseButtonRight
    )
    if bas is None or birak is None:
        return False

    Quartz.CGEventPost(tap, bas)
    time.sleep(0.015)
    Quartz.CGEventPost(tap, birak)
    return True


def _macos_kaydir(miktar: int) -> bool:
    """macOS'ta gecikmesiz piksel tabanlı Quartz kaydırma olayı gönderir."""
    import Quartz

    kaynak = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
    olay = Quartz.CGEventCreateScrollWheelEvent(
        kaynak, Quartz.kCGScrollEventUnitPixel, 1, int(miktar * 14)
    )
    if olay is None:
        return False
    Quartz.CGEventPost(Quartz.kCGSessionEventTap, olay)
    return True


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
            pyautogui.FAILSAFE = False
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
            self._kisayol_gonder(tuslar)
        return True

    def _kisayol_gonder(self, tuslar: list[str]) -> None:
        if self.platform == "darwin" and _macos_kisayol(tuslar):
            return
        if len(tuslar) == 1:
            self._gui().press(tuslar[0])
        else:
            self._gui().hotkey(*tuslar)

    def kaydir(self, miktar: int) -> None:
        if miktar == 0:
            return
        if self.kuru_calistirma:
            self.gecmis.append(f"kaydir:{miktar}")
            return
        if self.platform == "darwin":
            try:
                if _macos_kaydir(miktar):
                    return
            except Exception:
                pass
        self._gui().scroll(int(miktar))

    def _sag_tik(self) -> None:
        if self.platform == "darwin":
            try:
                if _macos_sag_tik():
                    return
            except Exception:
                pass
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
                betik = "set volume output muted " "(not (output muted of (get volume settings)))"
                subprocess.run(
                    ["osascript", "-e", betik],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        else:
            self._gui().press("volumemute")

    def _medya_oynat_duraklat(self) -> None:
        if self.platform == "darwin":
            with contextlib.suppress(Exception):
                _macos_medya_tusu(_NX_OYNAT_DURAKLAT)
        else:
            self._gui().press("playpause")

    def _ekran_goruntusu(self) -> None:
        self.ekran_goruntusu_klasoru.mkdir(parents=True, exist_ok=True)
        dosya_adi = f"ekran_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        hedef = self.ekran_goruntusu_klasoru / dosya_adi

        if self.platform == "darwin":
            subprocess.Popen(
                ["screencapture", "-x", str(hedef)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            self._gui().screenshot(str(hedef))

    def _sonraki_sekme(self) -> None:
        # Ctrl+Tab hem macOS (klavye düzeninden bağımsız) hem Windows'ta sekme değiştirir
        self._kisayol_gonder(["ctrl", "tab"])

    def _onceki_sekme(self) -> None:
        self._kisayol_gonder(["ctrl", "shift", "tab"])
