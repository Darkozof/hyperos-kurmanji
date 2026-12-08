<p align="center">
  <a href="README.md"><strong>English</strong></a> &nbsp;|&nbsp;
  <strong>Kurdî (Kurmancî)</strong> &nbsp;|&nbsp;
  <a href="README.tr.md"><strong>Türkçe</strong></a>
</p>

# Pakêta Zimanê Kurdî (Kurmancî) ji bo HyperOS

Projeya wergera **Kurdî (Kurmancî — alfabeya Latînî ya Hawarê)** ji bo cîhazên **Xiaomi, Redmi û POCO** (HyperOS 1 / 2 / 3 / 4 · Android 13–17). Bêyî ku pelên sîstemê û îmzeya APK'an xera bike, bi awayekî ewle û bi yek tikandinê rakirî dixebite.

---

## Taybetmendiyên Sereke

- **Koda Zimanê Gerdûnî ya Serbixwe (`ku-001`):** Tu zimanekî din naguherîne û li ser nanivîse. Bi koda gerdûnî ya UN M.49 **`ku-001`** di lîsteya **Mîheng → Ziman** de bi rêza alfabeyî di rêza **K**'yê de wekî **`Kurdî (Kurmancî)`** xuya dibe.
- **Berfirehiya Wergerê (%98,82+):**
  - **47 APK'ên RRO Overlay ên îmzeyî** (Mîheng, Navenda Kontrolê, Agahdarî, Dîmendera Kilîtkirî, Çarçoveya Sîstemê, Ewlehî, Pîl, Galerî, Serrastkerê Medyayê, Saet, Kes, Peyam, Nîşe, Salname, Rêveberê Pelan, Rewşa Hewayê, Hesabmakîne, Tomarkerê Dîmenderê û hwd.).
  - **Lihevhatina Gerdûnî ya POCO + Xiaomi / Redmi:** Di yek pelê ZIP de hem pakêtên POCO Global (`com.mi.android.globallauncher`, `com.mi.android.globalFileexplorer`, `com.xiaomi.calendar`) hem jî pakêtên Xiaomi / Redmi / EU (`com.miui.home`, `com.android.fileexplorer`, `com.android.calendar`, `com.miui.personalassistant`) hene; pakêtên ku li ser cîhazê tune bin bi bêdengî pasîf dimînin.
  - **64.357 / 65.124** nivîs (**%98,82**), **1.569 / 1.570** pirjimar (**%99,94**), **468 / 468** rêzik (**%100**) — bi giştî **45.157** tomarên bîra wergerê.
- **Bi Temamî Systemless û Ewle:** Dest nade `super.img`, `system`, `product`, `vbmeta` û îmzeya sepanên sîstemê. Tu her dem dikarî ji rêveberê rootê bigirî an rakî.
- **Piştgiriya KernelSU-Next (Bêyî Metamodul jî):** Bi saya magic-mount'a hundirîn (`--make-rprivate`) li ser cîhazên **KernelSU-Next** ên bê metamodul jî rasterast dixebite.
- **Pêveka Kamerayê (`MiuiCamera`):** Pêveka vebijarkî ya **LSPosed / Vector** (`56 KB`) ku bêyî guherandina îmzeya APK'a kamerayê **3.052 nivîs + 29 pirjimar** rasterast li kamerayê zêde dike.

---

## Pelên Daxistinê

| Pel | Ravekirin | Pêwîst e? |
| :--- | :--- | :--- |
| [`dist/HyperOS4_Kurmanji_Universal.zip`](dist/HyperOS4_Kurmanji_Universal.zip) | Pakêta zimanê sîstemê (**v4.2**, 47 RRO APK, Android 13–17 / HyperOS 1–4) | **Belê** |
| [`dist/KurmanjiCamera_LSPosed.apk`](dist/KurmanjiCamera_LSPosed.apk) | Pêveka Kurmancî ji bo Kamerayê (LSPosed / Vector pêwîst e) | Vebijarkî |
| [`review_kurmanji.html`](review_kurmanji.html) | Panela kontrol û serrastkirina wergerê ya bê-înternet (`67.008` rêz) | Ji bo dilxwazan |

---

## Rêbera Sazkirinê li ser Cîhazên Cûda

### Pêdivî
- Cîhazeke **Xiaomi, Redmi an POCO ya bi Root** û bootloader vekirî (Android 13–17 · HyperOS 1–4).
- Rêveberên rootê yên piştgirîkirî: **Magisk (v20.4+)**, **KernelSU**, **KernelSU-Next** *(bi metamodul an bê metamodul)*, **APatch**.
- *(Nîşe: Li ser cîhazên bê root / bootloader girtî ji ber parastina Android Verified Boot nayê sazkirin.)*

---

### 1. Sazkirina Pakêta Zimanê Sereke

#### Rêbaza A — Ji Telefonê (Magisk / KernelSU / KernelSU-Next / APatch)
1. Pelê [`dist/HyperOS4_Kurmanji_Universal.zip`](dist/HyperOS4_Kurmanji_Universal.zip) daxîne telefona xwe.
2. Rêveberê rootê veke:
   - **Magisk:** *Modûl* → *Ji depoyê saz bike* → `HyperOS4_Kurmanji_Universal.zip` hilbijêre.
   - **KernelSU / KernelSU-Next:** *Modûl* → *Saz bike* → `HyperOS4_Kurmanji_Universal.zip` hilbijêre.
   - **APatch:** *APModule* → *Saz bike* → `HyperOS4_Kurmanji_Universal.zip` hilbijêre.
3. Cîhazê **ji nû ve bide destpêkirin (Reboot)**.
4. Biçe **Mîheng → Mîhengên zêde → Ziman û têketin → Ziman** û **`Kurdî (Kurmancî)`** hilbijêre.

#### Rêbaza B — Ji Kombersê bi ADB
```bash
# 1. Modûlê bişîne cîhazê
adb push dist/HyperOS4_Kurmanji_Universal.zip /data/local/tmp/

# 2. Li gorî rêveberê rootê fermana guncaw bixebitîne:
# Ji bo KernelSU / KernelSU-Next:
adb shell "su -c '/data/adb/ksu/bin/ksud module install /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# Ji bo Magisk:
adb shell "su -c 'magisk --install-module /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# Ji bo APatch:
adb shell "su -c '/data/adb/ap/bin/apd module install /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# 3. Pelê demkî jê bibe û ji nû ve bide destpêkirin
adb shell "rm -f /data/local/tmp/HyperOS4_Kurmanji_Universal.zip"
adb reboot
```

#### Kontrolkirina Overlay'ên Çalak (Vebijarkî)
```bash
adb shell "cmd overlay list | grep org.kurmanji"
```
Divê li kêleka pakêtên li ser cîhaza te nîşana **`[x]`** (çalak) xuya bibe.

---

### 2. Sazkirina Pêveka Kamerayê (`MiuiCamera`) (Vebijarkî)

Sepana Kameraya stok a Xiaomi/POCO (`com.android.camera`) ji ber sînordariya `<overlayable>` metnên RRO napejirîne. Heke li ser cîhaza te **LSPosed** an **Vector** (Zygisk) sazkirî be:

1. Pelê [`dist/KurmanjiCamera_LSPosed.apk`](dist/KurmanjiCamera_LSPosed.apk) wekî sepaneke normal saz bike (`adb install -r dist/KurmanjiCamera_LSPosed.apk`).
2. Rêveberê **LSPosed / Vector** veke → **Modûl** → **Kurdî Kamera (HyperOS 4)** çalak bike.
3. Piştrast be ku **Kamera** (`com.android.camera`) hatiye nîşankirin *(bi xweber tê pêşniyarkirin)*.
4. Sepana Kamerayê bigire û ji nû ve veke *(ji nû ve destpêkirina telefonê ne pêwîst e)*.

> Dema tu zimanê sîstemê biguherînî Îngilîzî an Tirkî, Kamera jî bi xweber vedigere zimanê xwe yê orîjînal; pêvek tenê dema zimanê sîstemê `ku` be dixebite.

---

### 3. Nîşe ji bo Sepanên Partiya Sêyemîn (WhatsApp û hwd.)

- Sepanên li ser Google Play ku piştgiriya Kurmancî (`values-ku`) hene, bi xweber bi Kurmancî vedibin.
- Sepanên mîna **WhatsApp** formata xwe ya taybet (`.pack`/`.spo`) bi kar tînin û bi RRO nayên wergerandin. Tu dikarî zimanê her sepanekê bi serê xwe ji **Mîheng → Sepan → Zimanên sepanan** an bi ADB diyar bikî:
  ```bash
  adb shell cmd locale set-app-locales com.whatsapp --locales tr-TR
  ```

---

### 4. Rakirin (Vegerandina Rewşa Orîjînal)

1. Pêşî zimanê sîstemê ji **Mîheng → Ziman** vegerîne zimanekî din.
2. Ji Magisk / KernelSU / APatch modûla **HyperOS Kurmanji Language Pack** rake (û heke sazkirî be **Kurdî Kamera** jê bibe).
3. Cîhazê ji nû ve bide destpêkirin — sîstem %100 vedigere rewşa xwe ya orîjînal.

---

## Tu Çawa Dikarî Alîkariya Wergerê Bikî?

Ji bo ku wergera me ya Kurmancî hîn xwezayîtir û bêkêmasîtir bibe, **bêyî ku tu kodê bizanibî** jî dikarî alîkarî bikî!

1. Pelê **[`review_kurmanji.html`](review_kurmanji.html)** daxîne û li ser kombers an telefona xwe bi gerokê (bê înternet) veke.
2. Sepanê hilbijêre an peyvekê bigere û nivîsa Kurmancî rasterast serrast bike.
3. Bişkoja **"Değişiklikleri İndir (`edits.json`)"** bitikîne û pelê `edits.json` dakêşî.
4. Pelê `edits.json` bi rêya **GitHub Issue** an **Pull Request** parve bike.

Ji bo rêgezên wergerê, ferhenga bingehîn ([`config/glossary_ku.json`](config/glossary_ku.json)) û gavan li **[CONTRIBUTING.ku.md](CONTRIBUTING.ku.md)** binêre.

---

## Lîsans

Hemû nivîs, skrîpt û daneyên wergerê di bin **Lîsansa MIT** de tên parvekirin ([LICENSE](LICENSE)). Di vê depoyê de tu APK'ên sîstemê yên Xiaomi, Google an Android tune ne.
