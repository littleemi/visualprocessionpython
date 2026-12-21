# Visual Procession Python

Kamera görüntüsü üzerinden gerçek zamanlı el takibi (MediaPipe Hands + OpenCV) ile bilgisayar faresini kontrol eden Python projesi.

## Özellikler

- Hafif MediaPipe Hands (`model_complexity=0`) ve düşük gecikmeli kamera yakalama (`CAP_DSHOW`)
- Windows'ta doğrudan Win32 API (`SistemFaresi`) ile sıfır gecikmeli fare kontrolü (diğer sistemlerde PyAutoGUI)
- Avuç merkezi (`landmark 9`) tabanlı imleç hareketi, ölü bölge ve hıza duyarlı uyarlanabilir yumuşatma
- Histerezisli ve 2 kare onaylı baş parmak–işaret parmağı kıstırma tıklaması + tıklama anında imleç kilitleme
- `configs/ayarlar.json` üzerinden tüm parametrelerin yönetimi
- GitHub Actions CI (`ruff` lint/format + `unittest` birim testleri)

## Kurulum

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
```

## Çalıştırma ve Hızlı Kontrol

Windows'ta tek tıkla (veya terminalden):

```powershell
.\calistir.bat         # Lint (varsa) + Testler + Kamera uygulamasini baslatir
.\calistir.bat test    # Sadece lint (varsa) ve birim testlerini calistirir
.\calistir.bat lint    # Sadece ruff lint ve format kontrolu yapar
```

Doğrudan Python ile çalıştırma:

```powershell
python -m src.kamera
```

Kısayollar:
- `p`: Fare kontrolünü duraklat / devam ettir
- `d`: İskelet ve işaret çizimlerini aç / kapat (ekstra FPS için)
- `q`: Uygulamadan çık

## Kod Kalitesi ve Testler

```powershell
ruff check .
ruff format --check .
python -m unittest discover -s tests -v
```

Otomatik formatlama için:

```powershell
ruff check --fix .
ruff format .
```

## Takım İş Akışı ve PR Kuralları (Emir & Korkut)

- `main`: Sadece GitHub Actions CI'dan geçen ve ekip arkadaşının onayladığı Pull Request'ler ile güncellenir.
- `emir-gelistirme` / `korkut-gelistirme`: Haftalık geliştirme dalları.
- Her hafta sonunda kendi dalından `main` dalına PR açılır; PR şablonundaki kontrol listesi tamamlanıp inceleme sonrası birleştirilir.
