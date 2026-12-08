<p align="center">
  <a href="README.md"><strong>English</strong></a> &nbsp;|&nbsp;
  <a href="README.ku.md"><strong>Kurdî (Kurmancî)</strong></a> &nbsp;|&nbsp;
  <strong>Türkçe</strong>
</p>

# HyperOS Kurmancî (Kurdî) Dil Paketi

**Xiaomi, Redmi ve POCO** cihazlar için (HyperOS 1 / 2 / 3 / 4 · Android 13–17) sistem dosyalarını ve APK imzalarını hiç bozmadan, tamamen güvenli ve tek tıkla kaldırılabilir **Kurdî (Kurmancî — Hawar Latin alfabesi)** sistem yerelleştirme projesi.

---

## Öne Çıkan Özellikler

- **Bağımsız Evrensel Dil Kodu (`ku-001`):** Başka hiçbir dili ezmez; UN M.49 evrensel **`ku-001`** koduyla **Ayarlar → Diller** listesinde kendi ayrı satırında, alfabetik **K** sırasında **`Kurdî (Kurmancî)`** olarak yer alır.
- **Geniş Kapsam (%98,82+):**
  - **47 imzalı statik RRO Overlay APK** (Ayarlar, Kontrol Merkezi, Bildirimler, Kilit Ekranı, Sistem Çekirdeği, Güvenlik, Pil, Galeri, Medya Düzenleyici, Saat, Kişiler, Mesajlar, Notlar, Takvim, Dosya Yöneticisi, Hava Durumu, Hesap Makinesi, Ekran Kaydedici vb.).
  - **Hem POCO hem Xiaomi / Redmi Uyumlu:** Tek ZIP içinde hem POCO Global paketleri (`com.mi.android.globallauncher`, `com.mi.android.globalFileexplorer`, `com.xiaomi.calendar`) hem Xiaomi / Redmi / EU paketleri (`com.miui.home`, `com.android.fileexplorer`, `com.android.calendar`, `com.miui.personalassistant`) bulunur; cihazda bulunmayan hedef paketler sessizce pasif kalır.
  - **64.357 / 65.124** metin (**%98,82**), **1.569 / 1.570** çoğul (**%99,94**), **468 / 468** dizi (**%100**) — toplam **45.157** benzersiz çeviri kaydı.
- **Tamamen Systemless & Güvenli:** `super.img`, `system`, `product`, `vbmeta` ve sistem APK imzalarına hiç dokunmaz. İstediğiniz zaman root yöneticisinden kapatıp kaldırabilirsiniz.
- **Metamodülsüz KernelSU-Next Desteği:** Dahili izole (`--make-rprivate`) magic-mount yedeği sayesinde metamodül yüklü olmayan **KernelSU-Next** cihazlarda dahi ek kurulum gerekmeden çalışır.
- **Kamera (`MiuiCamera`) Eklentisi:** Stok `MiuiCamera.apk` içindeki `<overlayable>` kilidini APK imzasını bozmadan aşan `56 KB`'lık isteğe bağlı **LSPosed / Vector** eklentisi (**3.052 metin + 29 çoğul**).

---

## İndirilecek Dosyalar

| Dosya | Açıklama | Zorunlu mu? |
| :--- | :--- | :--- |
| [`dist/HyperOS4_Kurmanji_Universal.zip`](dist/HyperOS4_Kurmanji_Universal.zip) | Ana sistem dil paketi (**v4.2**, 47 RRO APK, Android 13–17 / HyperOS 1–4) | **Evet** |
| [`dist/KurmanjiCamera_LSPosed.apk`](dist/KurmanjiCamera_LSPosed.apk) | Kamera (`MiuiCamera`) Kurmancî eklentisi (LSPosed / Vector gerektirir) | İsteğe bağlı |
| [`review_kurmanji.html`](review_kurmanji.html) | Çevrimdışı çeviri inceleme ve düzeltme paneli (`67.008` satır) | Gönüllü çevirmenler için |

---

## Farklı Cihazlarda Kurulum ve Yükleme Adımları

### Gereksinimler
- **Bootloader kilidi açık ve Rootlu** bir Xiaomi, Redmi veya POCO cihaz (Android 13–17 · HyperOS 1–4).
- Desteklenen root yöneticileri: **Magisk (v20.4+)**, **KernelSU**, **KernelSU-Next** *(metamodüllü veya metamodülsüz)*, **APatch**.
- *(Not: Bootloader kilitli / rootsuz cihazlarda Android Verified Boot koruması nedeniyle sistem overlay modülü kurulamaz.)*

---

### 1. Ana Dil Paketini Kurma

#### Yöntem A — Telefondan Kurulum (Magisk / KernelSU / KernelSU-Next / APatch)
1. [`dist/HyperOS4_Kurmanji_Universal.zip`](dist/HyperOS4_Kurmanji_Universal.zip) dosyasını telefonunuza indirin.
2. Root yöneticinizi açın:
   - **Magisk:** *Modüller* → *Depolamadan yükle* → `HyperOS4_Kurmanji_Universal.zip` dosyasını seçin.
   - **KernelSU / KernelSU-Next:** *Modüller* → *Yükle* → `HyperOS4_Kurmanji_Universal.zip` dosyasını seçin.
   - **APatch:** *APModule* → *Yükle* → `HyperOS4_Kurmanji_Universal.zip` dosyasını seçin.
3. Kurulum bitince cihazı **yeniden başlatın**.
4. **Ayarlar → Ek ayarlar → Diller ve giriş → Diller** menüsüne gidin ve **`Kurdî (Kurmancî)`** seçeneğini seçin.

#### Yöntem B — Bilgisayardan ADB ile Kurulum
```bash
# 1. Modülü cihaza gönderin
adb push dist/HyperOS4_Kurmanji_Universal.zip /data/local/tmp/

# 2. Root yöneticinize göre uygun komutu çalıştırın:
# KernelSU / KernelSU-Next için:
adb shell "su -c '/data/adb/ksu/bin/ksud module install /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# Magisk için:
adb shell "su -c 'magisk --install-module /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# APatch için:
adb shell "su -c '/data/adb/ap/bin/apd module install /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# 3. Geçici dosyayı silip yeniden başlatın
adb shell "rm -f /data/local/tmp/HyperOS4_Kurmanji_Universal.zip"
adb reboot
```

#### Kurulum Doğrulama (İsteğe Bağlı)
```bash
adb shell "cmd overlay list | grep org.kurmanji"
```
Cihazınızda bulunan sistem paketlerinin karşısında **`[x]`** görünmelidir.

---

### 2. Kamera (`MiuiCamera`) Kurmancî Eklentisi (İsteğe Bağlı)

Stok Xiaomi/POCO Kamera uygulaması (`com.android.camera`), Xiaomi'nin APK içine koyduğu `<overlayable>` kısıtı nedeniyle RRO metinlerini kabul etmez. Cihazınızda **LSPosed** veya **Vector** (Zygisk) kuruluysa:

1. [`dist/KurmanjiCamera_LSPosed.apk`](dist/KurmanjiCamera_LSPosed.apk) dosyasını normal uygulama gibi kurun (`adb install -r dist/KurmanjiCamera_LSPosed.apk`).
2. **LSPosed / Vector** yöneticisini açın → **Modüller** → **Kurdî Kamera (HyperOS 4)** modülünü etkinleştirin.
3. Kapsam listesinde **Kamera** (`com.android.camera`) işaretli olsun *(otomatik önerilir)*.
4. Kamera uygulamasını son uygulamalardan kapatıp tekrar açın *(yeniden başlatma gerekmez)*.

> Sistem dilini Türkçeye veya İngilizceye alırsanız Kamera da otomatik olarak o dile döner; eklenti yalnızca sistem dili `ku` iken devreye girer.

---

### 3. 3. Parti Uygulamalar Hakkında Not (WhatsApp vb.)

- Play Store'da Kurmancî (`values-ku`) desteği bulunan uygulamalar sistem dili `Kurdî (Kurmancî)` seçildiğinde otomatik olarak Kurmancî açılır.
- **WhatsApp** gibi kendi özel ikili dil paketini (`.pack`/`.spo`) kullanan uygulamalar RRO ile çevrilemez. İstediğiniz tek bir uygulamayı sistem dilini bozmadan başka bir dile sabitlemek için **Ayarlar → Uygulamalar → Uygulama dilleri** menüsünü veya ADB komutunu kullanabilirsiniz:
  ```bash
  adb shell cmd locale set-app-locales com.whatsapp --locales tr-TR
  ```

---

### 4. Kaldırma (Geri Alma)

1. Önce sistem dilini **Ayarlar → Ek ayarlar → Diller** üzerinden Türkçe/İngilizce yapın.
2. Magisk / KernelSU / APatch içinden **HyperOS Kurmanji Language Pack** modülünü kaldırın (ve varsa **Kurdî Kamera** uygulamasını silin).
3. Cihazı yeniden başlatın — sistem %100 orijinal durumuna döner.

---

## Çeviriye Nasıl Destek Olabilirsiniz? (İnsan Çevirisi)

Kurmancî çevirilerimizi birlikte daha doğal ve hatasız hale getirmek için **hiç kod bilmeden bile** destek olabilirsiniz!

1. **[`review_kurmanji.html`](review_kurmanji.html)** dosyasını indirip bilgisayarınızda veya telefonunuzda tarayıcıyla (internetsiz) açın.
2. İstediğiniz uygulamayı seçin veya arama kutusundan kelime arayıp Kurmancî sütununu doğrudan düzenleyin.
3. Üstteki **"Değişiklikleri İndir (`edits.json`)"** düğmesine tıklayıp çıkan küçük `edits.json` dosyasını **GitHub Issues** veya **Pull Request** üzerinden paylaşın.

Ayrıntılı çeviri kuralları, temel sözlük ([`config/glossary_ku.json`](config/glossary_ku.json)) ve geliştirici akışı için **[CONTRIBUTING.tr.md](CONTRIBUTING.tr.md)** rehberine göz atın.

---

## Kaynak Koddan Derleme (Geliştiriciler İçin)

```bash
# 1. (Varsa) gönüllü düzeltmelerini uygula
python scripts/apply_edits.py edits.json

# 2. JSON çevirilerinden Android values-ku XML dosyalarını üret
python scripts/json_to_xml.py --values-dir values-ku

# 3. İmzalı statik RRO overlay APK'larını derle (yerel anahtar yoksa otomatik üretilir)
python scripts/build_overlays.py \
  --config config/packages_hyperos4.json \
  --out-dir dist/overlays_hyperos4 \
  --min-sdk 33

# 4. Evrensel Magisk / KernelSU / APatch modül ZIP'ini paketle
python scripts/build_universal_module.py \
  --overlays-dir dist/overlays_hyperos4 \
  --version 4.2 \
  --version-code 420 \
  --out dist/HyperOS4_Kurmanji_Universal.zip

# 5. Kamera LSPosed/Vector eklentisini derle
python scripts/build_camera_xposed.py

# 6. Çevrimdışı inceleme panelini yenile
python scripts/build_review_page.py
```

---

## Lisans

Bu projenin tüm betikleri, çeviri verileri ve araçları **MIT Lisansı** altında paylaşılmaktadır ([LICENSE](LICENSE)). Depoda hiçbir telifli Xiaomi/Google/Android sistem APK dosyası yer almaz.
