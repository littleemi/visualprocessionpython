# Visual Procession Python

Kamera görüntüsü üzerinden gerçek zamanlı el takibi (MediaPipe Hands + OpenCV) ile bilgisayar faresini, hassas nişan almayı, sayfa kaydırmayı, tutup taşımayı ve uygulama kısayollarını mod değiştirmeden dinamik olarak kontrol eden Python projesi.

## El Hareketleri Hızlı Rehberi

| Hareket | İşlev |
| :--- | :--- |
| **İşaret Parmağı (Lazer İşaretçi)** | Kolu oynatmadan parmağını doğrulttuğun yere (`5 → 8` ışını + One-Euro Filter) imleç doğrudan gider |
| **Baş Parmak → İşaret Gövdesi (`6–7`)** | Kısa dokun-çek: **Sol Tık** / 2 dokun-çek: **Çift Tık** (3 karelik hedef korumalı `CiftTikCapasi`) |
| **Gövdeye Değdirip Tut (`0.55 sn`)** | **Tutup Taşıma (`TASIYOR`)** — sağ kaydırma çubuğunda otomatik X-kilidi (`CUBUK TASI`) |
| **4 Parmak Açık (`01111`)** | **Sayfa Kaydırma (`SAYFA KAYDIR`)** — elini aşağı/yukarı oynatarak akıcı scroll |
| **Açık Avuç (`11111`)** | İmleci anında durdurur (`IMLEC DURDU`) |
| **Barış (`01100`)** | YouTube açar |
| **3 Parmak (`01110`)** | Spotify Web açar |
| **Rock (`01001`)** | Hesap Makinesi açar |
| **Telefon (`10001`)** | Not Defteri açar |

*Tüm eşikler, hassasiyetler ve hareket → uygulama/site eşleşmeleri `configs/ayarlar.json` dosyasından özelleştirilebilir.*

## Teknik Mimari ve Optimizasyonlar

- **Performans:** MediaPipe Lite (`model_complexity=0`), DirectShow (`CAP_DSHOW`), tek-geçişli alt-piksel (`float`) landmark çıkarımı ve Windows'ta sıfır gecikmeli Win32 API (`SistemFaresi`).
- **Kararlılık:** Normalize `0..1` uzayda `OneEuroFiltre`, tek karelik hayalet sıçrama koruması (outlier clamp), 3 karelik `DurumKararlilikFiltresi` ve `CiftTikCapasi` (Windows 4 px çift tık uyumu).
- **Mühendislik Standartları:** `pyproject.toml` (`ruff` lint/format + `pytest`), `requirements.txt` / `requirements-dev.txt`, GitHub Actions CI ve PR şablonu.

## Kurulum

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
```

## Çalıştırma ve Doğrulama

```powershell
.\calistir.bat         # Lint + Testler + Kamera uygulamasini baslatir
.\calistir.bat test    # Sadece lint ve birim testlerini calistirir
.\calistir.bat lint    # Sadece ruff lint ve format kontrolu yapar
```

Uygulama kısayolları: `p` (Duraklat) · `d` (Çizim/Rehber aç-kapat) · `q` (Çıkış)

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
