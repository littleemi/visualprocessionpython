# Visual Procession Python

Kamera görüntüsü üzerinden gerçek zamanlı el takibi (MediaPipe Hands + OpenCV) ile bilgisayar faresini, hassas lazer nişan almayı, sayfa kaydırmayı, tutup taşımayı ve sistem/medya el komutlarını çapraz platformda (Windows / macOS / Linux) kontrol eden Python projesi.

## El Hareketleri Hızlı Rehberi

### Fare ve Gezinme (`configs/ayarlar.json`)

| Hareket | İşlev |
| :--- | :--- |
| **İşaret Parmağı (Lazer İşaretçi)** | Kolu oynatmadan parmağını doğrulttuğun yere (`5 → 8` ışını + One-Euro Filter) imleç doğrudan gider |
| **Baş Parmak → İşaret Gövdesi (`6–7`)** | Kısa dokun-çek: **Sol Tık** / 2 dokun-çek: **Çift Tık** (hedef korumalı `HedefKorumaTamponu`) |
| **Gövdeye Değdirip Tut (`0.55 sn`)** | **Tutup Taşıma (`TASIYOR`)** — sağ kaydırma çubuğunda otomatik X-kilidi (`CUBUK TASI`) |
| **4 Parmak Açık (`01111`)** | **Sayfa Kaydırma (`SAYFA KAYDIR`)** — elini aşağı/yukarı oynatarak akıcı scroll |
| **Açık Avuç (`11111`)** | İmleci anında durdurur (`IMLEC DURDU`) |

### Sistem ve Medya Jest Komutları (`configs/komutlar.json`, `'c'` ile aç/kapa)

Varsayılan olarak saf fare gezinmesiyle çakışmaması için kapalı başlar; çalışma anında **`c`** tuşuyla (veya `configs/komutlar.json` içinde `"aktif": true` yaparak) anında açılabilir:

| Jest | Komut | İşlev |
| :--- | :--- | :--- |
| **Orta Parmak + Başparmak Kıstırma** (yüzük/serçe açık) | `sag_tik` | Sağ tık |
| **Yumruk** | `medya_oynat_duraklat` | Medya oynat / duraklat |
| **Başparmak Yukarı** (basılı tutunca tekrarlar) | `ses_ac` | Sistem sesini artırır |
| **Başparmak Aşağı** (basılı tutunca tekrarlar) | `ses_kis` | Sistem sesini azaltır |
| **Boynuz (İşaret + Serçe)** | `ekran_goruntusu` | `ekran_goruntuleri/` içine ekran görüntüsü kaydeder |
| **İki Parmak Dikey Hareket (Barış)** | `kaydir_yukari` / `kaydir_asagi` | Akıcı sayfa kaydırma (scroll) |

*Fare hassasiyeti ve lazer kalibrasyonu `configs/ayarlar.json`, sistem/medya jest eşlemeleri ise `configs/komutlar.json` üzerinden özelleştirilebilir (`"kisayol:mod+c"` biçiminde çapraz platform özel klavye kısayolları da desteklenir).*

## Teknik Mimari ve Optimizasyonlar

- **Performans:** Arka plan okuma thread'i (`KareYakalayici`), MediaPipe Lite (`model_complexity=0`, `416px`), DirectShow (`CAP_DSHOW`), tek-geçişli alt-piksel (`float`) landmark çıkarımı ve Windows'ta sıfır gecikmeli Win32 API (`SistemFaresi`).
- **Kararlılık:** Normalize `0..1` uzayda `OneEuroFiltre`, tek karelik hayalet sıçrama koruması, 4 karelik `DurumKararlilikFiltresi`, `HedefKorumaTamponu` ve `TikVeSurukleKontrolcu`.
- **Çakışmasız Modüler Ayrım (`src/el_durumu.py` + `src/komutlar/`):** Saf gezinme durum yönetimi (`src/el_durumu.py`: fare / 4 parmak kaydırma / açık avuç duraklatma) ayrı modüldedir; sistem/medya jest paketi (`src/komutlar/`) repoda mevcut olduğunda `src/kamera.py` tarafından tak-çalıştır olarak otomatik bağlanır ve `'c'` tuşuyla açılıp kapatılır.
- **Mühendislik Standartları:** `pyproject.toml` (`ruff` lint/format + `pytest`), çapraz platform `requirements.txt` / `requirements-dev.txt`, GitHub Actions CI ve PR şablonu.

## Kurulum

### Windows (PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
```

### macOS / Linux (Terminal)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

> **macOS İzin Notu:** Uygulamanın çalışması için **Sistem Ayarları → Gizlilik ve Güvenlik** altından kullandığınız Terminale/IDE'ye **Kamera** ve **Erişilebilirlik (Accessibility)** izinlerini vermeniz gerekir.

## Çalıştırma ve Doğrulama

```powershell
# Windows:
.\calistir.bat         # Lint + Testler + Kamera uygulamasini baslatir
.\calistir.bat test    # Sadece lint ve birim testlerini calistirir
.\calistir.bat lint    # Sadece ruff lint ve format kontrolu yapar
```

```bash
# macOS / Linux:
./calistir.sh          # Lint + Testler + Kamera uygulamasini baslatir
./calistir.sh test     # Sadece lint ve birim testlerini calistirir
./calistir.sh lint     # Sadece ruff lint ve format kontrolu yapar
```

Uygulama kısayolları: `p` (Duraklat) · `c` (Jest komutları aç-kapat) · `d` (Çizim/Rehber aç-kapat) · `q` (Çıkış)

## Kod Kalitesi ve Testler

```powershell
ruff check .
ruff format --check .
python -m unittest discover -s tests -v
pytest -v
```

## Takım İş Akışı (Emir & Korkut)

- `main`: Sadece GitHub Actions CI'dan geçen ve ekip arkadaşının onayladığı Pull Request'ler ile güncellenir.
- `emir-gelistirme` / `korkut-gelistirme`: Haftalık geliştirme dalları.
