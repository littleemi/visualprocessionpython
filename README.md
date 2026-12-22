# Visual Procession Python

Kamera görüntüsü üzerinden gerçek zamanlı el takibi (MediaPipe Hands + OpenCV) ile bilgisayar faresini kontrol eden Python projesi.

## Özellikler

- Kamera görüntüsünden tek el eklem noktalarını (21 landmark) tespit etme
- Aktif çerçeve payı (ekran köşelerine rahat erişim) ve EMA imleç yumuşatma
- El boyutuna göre normalize edilmiş baş parmak–işaret parmağı kıstırma (pinch) sol tıklaması
- Sabit el pozlarıyla sistem komutları (sağ tık, ses aç/kıs, medya oynat/duraklat, ekran görüntüsü)
- Hareketli jestler: iki parmakla akıcı sayfa kaydırma (scroll) ve üç parmakla yatay savurma (sekme değiştirme)
- `configs/ayarlar.json` ve `configs/komutlar.json` ile özelleştirilebilir fare, jest ve özel klavye kısayolları
- Hem Windows hem macOS desteği, anlık FPS ve aktif jest/komut göstergesi

## El Hareketleri ve Komutlar

| Hareket | Aksiyon |
|---|---|
| Açık el (5 parmak) | Nötr / imleç taşıma |
| Başparmak + işaret kıstır | Sol tık |
| Başparmak + orta parmak kıstır | Sağ tık |
| Yumruk | Medya oynat / duraklat |
| Başparmak yukarı / aşağı | Ses aç / kıs (basılı tuttukça devam eder) |
| Boynuz (işaret + serçe) | Ekran görüntüsü (`ekran_goruntuleri/`) |
| İki parmak dikey hareket | Akıcı sayfa kaydırma (scroll) |
| Üç parmak sağa / sola savurma | Sonraki / önceki sekme |

`configs/komutlar.json` içindeki `eslemeler` bölümünde hazır komutların yanında `"kisayol:mod+c"` biçiminde kendi klavye kısayollarınızı da tanımlayabilirsiniz (`mod` macOS'ta `command`, Windows'ta `ctrl` olarak çalışır).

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
- `p`: El takibi ve kontrolü duraklat / devam ettir
- `c`: El komutlarını aç / kapat (sadece fare moduna geç)
- `d`: İskelet çizimini aç / kapat
- `q`: Uygulamadan çık

## Testler

```powershell
python -m unittest discover -s tests -v
```

## Takım İş Akışı (Emir & Korkut)

- `main`: Sadece testleri geçen ve gözden geçirilmiş (PR) kodlar birleştirilir.
- `emir-gelistirme` / `korkut-gelistirme`: Haftalık geliştirme dalları.
- Her hafta sonunda `main` dalına Pull Request açılarak ilerleme birleştirilir.
