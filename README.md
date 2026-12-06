# Visual Procession Python

Kamera görüntüsü üzerinden gerçek zamanlı el takibi (MediaPipe Hands + OpenCV) ile bilgisayar faresini kontrol eden Python projesi.

## Özellikler (v0.1)

- Kamera görüntüsünden tek el eklem noktalarını (21 landmark) tespit etme
- Aktif çerçeve payı (ekran köşelerine rahat erişim) ve EMA imleç yumuşatma
- El boyutuna göre normalize edilmiş baş parmak–işaret parmağı kıstırma (pinch) tıklaması
- `configs/ayarlar.json` üzerinden yapılandırılabilir kamera, takip ve fare ayarları
- Anlık FPS göstergesi ve `p` tuşu ile kontrolü duraklatma/devam ettirme

## Kurulum

### Windows (PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### macOS / Linux (Terminal)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

> **macOS İzin Notu:** Uygulamanın çalışması için **Sistem Ayarları → Gizlilik ve Güvenlik** altından kullandığınız Terminale/IDE'ye **Kamera** ve **Erişilebilirlik (Accessibility)** izinlerini vermeniz gerekir.

## Çalıştırma

Proje kök dizininden:

```bash
# Windows:
calistir.bat
# macOS / Linux:
./calistir.sh
# veya doğrudan Python ile:
python -m src.kamera
```

Kısayollar:
- `p`: El takibi ile fare kontrolünü duraklat / devam ettir
- `q`: Uygulamadan çık

## Testler

```powershell
python -m unittest discover -s tests -v
```

## Takım İş Akışı (Emir & Korkut)

- `main`: Sadece testleri geçen ve gözden geçirilmiş (PR) kodlar birleştirilir.
- `emir-gelistirme` / `korkut-gelistirme`: Haftalık geliştirme dalları.
- Her hafta sonunda `main` dalına Pull Request açılarak ilerleme birleştirilir.
