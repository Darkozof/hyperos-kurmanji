<p align="center">
  <a href="CONTRIBUTING.md"><strong>English</strong></a> &nbsp;|&nbsp;
  <a href="CONTRIBUTING.ku.md"><strong>Kurdî (Kurmancî)</strong></a> &nbsp;|&nbsp;
  <strong>Türkçe</strong>
</p>

# Katkıda Bulunma Rehberi

**HyperOS Kurmancî** çevirisini daha doğal, akıcı ve kusursuz hale getirmek için yapacağınız her türlü düzeltme, kelime önerisi ve cihaz test bildirimi çok değerlidir. **Yazılım veya kod bilmenize gerek yoktur!**

---

## Yöntem 1: Kod Bilmeden Tarayıcıdan Çeviri Düzeltme (En Kolay Yol)

1. Depodaki **[`review_kurmanji.html`](review_kurmanji.html)** dosyasını bilgisayarınıza veya telefonunuza indirin.
2. Dosyaya çift tıklayarak herhangi bir tarayıcıda (Chrome, Firefox, Edge, Safari) **internetsiz** olarak açın.
3. Üstteki **★ Öne Çıkan Ana Menüler** sekmesinden veya uygulama sekmelerinden (`Ayarlar`, `Kontrol Merkezi`, `Kamera`, `Notlar` vb.) gözden geçirmek istediğiniz bölümü seçin ya da arama kutusuna Türkçe/İngilizce/Kurmancî bir kelime yazın.
4. Sağdaki **Kurmancî Çeviri (Düzenlenebilir)** kutucuğunda dilediğiniz düzeltmeyi yapın *(yaptığınız değişiklikler tarayıcınızda otomatik kaydedilir ve sarı renkle işaretlenir)*.
5. İşiniz bitince sağ üstteki **"Değişiklikleri İndir (`edits.json`)"** düğmesine tıklayın.
6. İndirdiğiniz küçük `edits.json` dosyasını:
   - GitHub'da yeni bir **Issue** açıp içine sürükleyip bırakarak paylaşın, **veya**
   - Depoyu fork'layıp bir **Pull Request** ile gönderin.

---

## Yöntem 2: Temel Terimler Sözlüğünü İyileştirme

Sistem genelinde tüm cümleler ortak bir terim sözlüğüne dayanır: **[`config/glossary_ku.json`](config/glossary_ku.json)** (`271` temel telefon/HyperOS terimi).

Örneğin `"Do not disturb": "Aciz neke"` veya `"Flashlight": "Çira"` gibi temel bir terimin daha doğru bir Kurmancî karşılığı olduğunu düşünüyorsanız, doğrudan bir **Issue** açarak:
```text
Mevcut: ...
Önerilen: ...
Açıklama / Bağlam: ...
```
şeklinde bildirmeniz yeterlidir. Sözlük güncellendiğinde değişiklik ilgili tüm paketlere tutarlı biçimde yansıtılır.

---

## Yöntem 3: Geliştiriciler İçin Pull Request Akışı

1. Depoyu fork'layın ve kendi dalınızı (branch) oluşturun.
2. `edits.json` dosyanızı uygulayın veya `translations/` / `config/glossary_ku.json` dosyalarını düzenleyin:
   ```bash
   python scripts/apply_edits.py edits.json
   python scripts/json_to_xml.py --values-dir values-ku
   python scripts/validate_xml.py
   ```
3. Değişikliklerinizin XML ve yer tutucu doğrulamasından **sıfır hata** ile geçtiğinden emin olun.
4. `review_kurmanji.html` dosyasını yeniden üretin (`python scripts/build_review_page.py`) ve Pull Request açın.

> **Önemli:** Pull Request'lere kesinlikle stok Xiaomi APK dosyaları (`work/`) veya kişisel imzalama anahtarları (`keys/*.jks`) eklemeyin.

---

## Kurmancî Çeviri Kuralları

1. **Alfabe:** Yalnızca **Kurmancî Hawar Latin alfabesi** (`a b c ç d e ê f g h i î j k l m n o p q r s ş t u û v w x y z`) kullanın. Arap/Soranî harfleri kullanmayın.
2. **Yer Tutuculara Dokunmayın:** `%s`, `%d`, `%1$s`, `%2$d`, `%.1f`, `%%`, `\n`, `{0,number,integer}` ve HTML etiketleri (`<b>`, `</b>`, `<u>` vb.) İngilizce kaynakta nasıl geçiyorsa **birebir aynı sayıda ve biçimde** korunmalıdır.
3. **Tarih / Saat Kalıpları:** `EEEE MM/dd`, `HH:mm`, `yyyy-MM-dd` gibi Java `SimpleDateFormat` kalıplarındaki biçim harflerini çevirmeyin.
4. **Marka ve Evrensel Teknik Terimler:** `Wi-Fi`, `Bluetooth`, `NFC`, `VPN`, `SIM`, `PIN`, `GPS`, `5G`, `4G`, `USB`, `HyperOS`, `Xiaomi`, `Redmi`, `POCO`, `Android`, `Google`, `SMS`, `MMS`, `HDR`, `AI`, `Game Turbo` gibi terimler olduğu gibi korunur.
5. **Kısalık & Doğallık:** Telefon butonları ve menü başlıkları dar alanlarda göründüğü için kısa, doğal ve günlük Kurmancî ifadeler tercih edin.

---

## Cihaz Test Bildirimi

Farklı bir Xiaomi / Redmi / POCO modelinde kurup test ettiyseniz, lütfen bir **Issue** açarak:
- Cihaz modeli ve kod adı *(ör. Redmi Note 13 Pro / `garnet`)*
- HyperOS ve Android sürümü *(ör. HyperOS 2 / Android 15)*
- Root yöneticisi *(Magisk / KernelSU / KernelSU-Next / APatch)*
- Çalışan / eksik kalan paketler veya ekran görüntüleri

bilgilerini paylaşın; böylece uyumluluk listemizi büyütebiliriz. Teşekkürler / **Spas!**
