<p align="center">
  <strong>English</strong> &nbsp;|&nbsp;
  <a href="CONTRIBUTING.ku.md"><strong>Kurdî (Kurmancî)</strong></a> &nbsp;|&nbsp;
  <a href="CONTRIBUTING.tr.md"><strong>Türkçe</strong></a>
</p>

# Contributing Guide

Every correction, terminology suggestion, and device test report helps make **HyperOS Kurmanji** more natural and accurate. **No coding experience is required!**

---

## Method 1: Edit Translations in Your Browser (No Coding Needed)

1. Download **[`review_kurmanji.html`](review_kurmanji.html)** to your PC or phone.
2. Open it offline in any web browser (Chrome, Firefox, Edge, Safari).
3. Pick an app/package tab (Settings, Control Center, Camera, Notes, etc.) or search by English, Turkish, or Kurmanji text.
4. Edit any row directly in the **Kurmanji** column *(changes are auto-saved in your browser and highlighted in yellow)*.
5. Click **"Değişiklikleri İndir (`edits.json`)"** at the top right to download your `edits.json` file.
6. Share `edits.json` by opening a **GitHub Issue** (drag & drop the file) or submitting a **Pull Request**.

---

## Method 2: Suggest Core Glossary Improvements

All translations follow a shared terminology file: **[`config/glossary_ku.json`](config/glossary_ku.json)** (`271` core Android/HyperOS terms).

If you see a better standard Kurmanji equivalent for a core term (e.g., `"Do not disturb": "Aciz neke"`, `"Flashlight": "Çira"`), simply open a **GitHub Issue** with:
```text
Current: ...
Suggested: ...
Context: ...
```
Once approved, the change is propagated consistently across all relevant packages.

---

## Method 3: Developer Pull Request Workflow

1. Fork this repository and create a new branch.
2. Apply `edits.json` or edit files under `translations/` / `config/glossary_ku.json`:
   ```bash
   python scripts/apply_edits.py edits.json
   python scripts/json_to_xml.py --values-dir values-ku
   python scripts/validate_xml.py
   ```
3. Ensure XML syntax and placeholder validation pass with zero errors.
4. Regenerate `review_kurmanji.html` (`python scripts/build_review_page.py`) and open a Pull Request.

> **Important:** Never commit proprietary stock Xiaomi APKs (`work/`) or private signing keystores (`keys/*.jks`).

---

## Kurmanji Translation Guidelines

1. **Alphabet:** Use **Kurmanji Hawar Latin script only** (`a b c ç d e ê f g h i î j k l m n o p q r s ş t u û v w x y z`). Do not use Arabic/Sorani characters.
2. **Preserve Placeholders Exactly:** Keep `%s`, `%d`, `%1$s`, `%2$d`, `%.1f`, `%%`, `\n`, `{0,number,integer}`, and HTML tags (`<b>`, `</b>`, `<u>`, etc.) identical in count and format to the English source.
3. **Date/Time Patterns:** Never translate Java `SimpleDateFormat` letters such as `EEEE MM/dd`, `HH:mm`, or `yyyy-MM-dd`.
4. **Keep Brand & Universal Tech Terms:** Leave `Wi-Fi`, `Bluetooth`, `NFC`, `VPN`, `SIM`, `PIN`, `GPS`, `5G`, `4G`, `USB`, `HyperOS`, `Xiaomi`, `Redmi`, `POCO`, `Android`, `Google`, `SMS`, `MMS`, `HDR`, `AI`, `Game Turbo` unchanged.
5. **Concise & Natural UI Copy:** Prefer short, natural everyday Kurmanji phrases that fit cleanly on mobile buttons and menus.

---

## Device Test Reports

If you test the pack on another Xiaomi, Redmi, or POCO device, please open an **Issue** with:
- Device model & codename *(e.g. Redmi Note 13 Pro / `garnet`)*
- HyperOS & Android version *(e.g. HyperOS 2 / Android 15)*
- Root manager *(Magisk / KernelSU / KernelSU-Next / APatch)*
- Working / missing packages or screenshots

Thank you / **Spas!**
