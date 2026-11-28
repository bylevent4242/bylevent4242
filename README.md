# Dede & Nine — Shorts Otomasyonu

Bölüm metni yaz → GitHub videoyu kendisi üretir → YouTube'a gider.
Video başına AI-video kredisi **yok**: karakterler ve sahne kodla çizilir.
Tek değişken maliyet ElevenLabs seslendirmesi (karakter sayısı kadar).

```
episodes/xxx.yaml ──► ElevenLabs (ses) ──► animasyon (ağız senkronu, göz kırpma,
                                            kafa hareketi, altyazı) ──► MP4 1080x1920
                                                         │
                       GitHub Release (herkese açık link) ┴─► vidIQ ile YouTube'a yayın
                                                           └► (denetim sonrası) doğrudan YouTube API
```

## Klasörler
| Yol | Ne işe yarar |
|---|---|
| `config.yaml` | Ses ID'leri, video ayarları, fon müziği |
| `episodes/` | Her bölüm bir YAML dosyası |
| `studio/characters.py` | Dede ve Nine çizimleri |
| `studio/scene.py` | Salon arka planı |
| `studio/render.py` | Videoyu üreten ana motor |
| `studio/tts.py` | ElevenLabs bağlantısı (önbellekli: aynı replik iki kez ücretlenmez) |
| `studio/upload_youtube.py` | Doğrudan YouTube yükleme (isteğe bağlı) |

## Kurulum (bir kerelik)
1. GitHub'da **herkese açık (public)** bir repo aç, bu klasörü yükle.
   Public olmalı ki vidIQ videoyu Release linkinden çekebilsin. Gizli bilgi repoda durmaz, Secrets'ta durur.
2. **Settings → Secrets and variables → Actions → New repository secret**
   - `ELEVENLABS_API_KEY` = ElevenLabs → Profile → API Keys
3. `config.yaml` içinde `BURAYA_DEDE_SES_ID` / `BURAYA_NINE_SES_ID` yerine ses ID'lerini yaz.

## Yeni bölüm
`episodes/` içine yeni `.yaml` ekleyip kaydet (commit). Actions sekmesinde
"Bölüm üret" çalışır; bitince Release'de MP4 linki olur. Ses anahtarı yoksa
test sesiyle üretir (ağız hareketlerini denemek için) ve bu video yayınlanmaz.

## Yayın
- **vidIQ yolu (şimdilik ana yol):** Claude, Release linkini vidIQ'ya aktarır,
  YouTube gönderisi taslağını hazırlar, sen onaylayınca yayınlar. YouTube'a gönderim ücretsiz.
- **Doğrudan API yolu:** Google, denetimden geçmemiş API projelerinden gelen
  videoları kalıcı olarak gizli yapar. Denetim onaylanırsa `studio/get_youtube_token.py`
  ile anahtarları al, Secrets'a `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`
  ekle ve **Variables**'a `UPLOAD_MODE = api` yaz.

## Yerelde deneme
```
pip install -r requirements.txt   # + ffmpeg
python studio/render.py episodes/001-akilli-telefon.yaml
```
