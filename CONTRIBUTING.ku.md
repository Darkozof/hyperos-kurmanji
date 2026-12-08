<p align="center">
  <a href="CONTRIBUTING.md"><strong>English</strong></a> &nbsp;|&nbsp;
  <strong>Kurdî (Kurmancî)</strong> &nbsp;|&nbsp;
  <a href="CONTRIBUTING.tr.md"><strong>Türkçe</strong></a>
</p>

# Rêbera Alîkariyê û Beşdariyê

Her serrastkirin, pêşniyara peyvê û rapora testa cîhazê ji bo ku **HyperOS Kurmancî** hîn xwezayîtir û bêkêmasîtir bibe pir bi qîmet e. **Pêwîstî bi zanîna kodê tune ye!**

---

## Rêbaza 1: Bê Zanîna Kodê ji Gerokê Wergerê Serrast Bike (Rêya Herî Hêsan)

1. Pelê **[`review_kurmanji.html`](review_kurmanji.html)** daxîne kombers an telefona xwe.
2. Li ser pelê du caran bitikîne û di her gerokekê de (Chrome, Firefox, Edge, Safari) **bê înternet** veke.
3. Ji tabloyên jorîn sepanekê hilbijêre (`Mîheng`, `Navenda Kontrolê`, `Kamera`, `Nîşe` û hwd.) an peyvekê bi Kurmancî, Îngilîzî an Tirkî bigere.
4. Di stûna **Kurmancî** de rasterast serrastkirina xwe binivîse *(guherîn di geroka te de bi xweber tên tomarkirin û bi rengê zer tên nîşankirin)*.
5. Dema tu qedandî, li jorê rastê bişkoja **"Değişiklikleri İndir (`edits.json`)"** bitikîne da ku pelê `edits.json` dakêşî.
6. Pelê `edits.json` bi vekirina **GitHub Issue** (pelê bikşîne û berde hundir) an bi **Pull Request** parve bike.

---

## Rêbaza 2: Pêşxistina Ferhenga Têgehên Bingehîn

Hemû werger li ser ferhengeke hevpar tên avakirin: **[`config/glossary_ku.json`](config/glossary_ku.json)** (`271` têgehên sereke yên Android/HyperOS).

Heke ji bo têgeheke bingehîn (mînak: `"Do not disturb": "Aciz neke"`, `"Flashlight": "Çira"`) pêşniyareke te ya baştir hebe, tenê **GitHub Issue** veke û binivîse:
```text
Niha: ...
Pêşniyar: ...
Şîrove / Çarçove: ...
```

---

## Rêbaza 3: Ji bo Pêşdebiran (Pull Request)

1. Depoyê fork bike û şaxeke nû (branch) çêbike.
2. Pelê `edits.json` bicîh bîne an pelên di `translations/` û `config/glossary_ku.json` de biguherîne:
   ```bash
   python scripts/apply_edits.py edits.json
   python scripts/json_to_xml.py --values-dir values-ku
   python scripts/validate_xml.py
   ```
3. Piştrast be ku kontrola XML û cîhgiran (`%s`, `%1$d`) bê tu çewtî derbas bibe.
4. Pelê `review_kurmanji.html` ji nû ve çêbike (`python scripts/build_review_page.py`) û Pull Request veke.

> **Girîng:** Tu carî APK'ên orîjînal ên Xiaomi (`work/`) an mifteyên îmzeyê (`keys/*.jks`) li Pull Request zêde neke.

---

## Rêgezên Wergera Kurmancî

1. **Alfabe:** Tenê **alfabeya Latînî ya Hawarê** (`a b c ç d e ê f g h i î j k l m n o p q r s ş t u û v w x y z`) bi kar bîne. Tîpên Erebî/Soranî bi kar neyne.
2. **Cîhgiran Bêguherîn Bihêle:** `%s`, `%d`, `%1$s`, `%2$d`, `%.1f`, `%%`, `\n`, `{0,number,integer}` û etîketên HTML (`<b>`, `</b>`, `<u>`) divê bi heman hejmar û awayê çavkaniya Îngilîzî bimînin.
3. **Qalibên Dîrok û Demê:** Tîpên qalibê `SimpleDateFormat` (mînak: `EEEE MM/dd`, `HH:mm`, `yyyy-MM-dd`) wernegerîne.
4. **Têgehên Teknîkî û Marqe:** `Wi-Fi`, `Bluetooth`, `NFC`, `VPN`, `SIM`, `PIN`, `GPS`, `5G`, `4G`, `USB`, `HyperOS`, `Xiaomi`, `Redmi`, `POCO`, `Android`, `Google`, `SMS`, `MMS`, `HDR`, `AI`, `Game Turbo` wekî xwe bihêle.
5. **Kurt û Xwezayî:** Ji bo bişkoj û menuyên telefonê îfadeyên kurt, zelal û rojane yên Kurmancî hilbijêre.

---

## Rapora Testa Cîhazan

Heke te pakêt li ser cîhazeke din a Xiaomi, Redmi an POCO ceriband, ji kerema xwe **Issue** veke û van agahiyan binivîse:
- Modela cîhazê û navê kodê *(mînak: Redmi Note 13 Pro / `garnet`)*
- Guhertoya HyperOS û Android *(mînak: HyperOS 2 / Android 15)*
- Rêveberê rootê *(Magisk / KernelSU / KernelSU-Next / APatch)*
- Pakêtên ku dixebitin an kêmasiyên ku te dîtin

**Spas!**
