<p align="center">
  <strong>English</strong> &nbsp;|&nbsp;
  <a href="README.ku.md"><strong>Kurdî (Kurmancî)</strong></a> &nbsp;|&nbsp;
  <a href="README.tr.md"><strong>Türkçe</strong></a>
</p>

# HyperOS Kurmanji (Kurdî) Localization Pack

A standalone, systemless **Kurmanji Kurdish (`Kurdî (Kurmancî)`, Hawar Latin alphabet)** localization project for rooted **Xiaomi, Redmi, and POCO** devices running **HyperOS 1 / 2 / 3 / 4 (Android 13–17)** — without modifying system partitions or breaking APK signatures.

---

## Key Features

- **Dedicated Universal Locale (`ku-001`):** Does not overwrite any existing language. Adds **`Kurdî (Kurmancî)`** as its own standalone entry in **Settings → Languages** in alphabetical order under **K**, using the universal UN M.49 `ku-001` locale tag.
- **High Coverage (98.82%+):**
  - **47 signed static RRO Overlay APKs** covering Android Framework, HyperOS Framework, SystemUI, Control Center, Settings, Security Center, Battery, Gallery, Media Editor, Clock, Contacts, Messages, Notes, Calendar, File Manager, Weather, Calculator, Screen Recorder, and more.
  - **Universal POCO + Xiaomi / Redmi Compatibility:** A single ZIP includes both POCO Global targets (`com.mi.android.globallauncher`, `com.mi.android.globalFileexplorer`, `com.xiaomi.calendar`) and Xiaomi / Redmi / EU targets (`com.miui.home`, `com.android.fileexplorer`, `com.android.calendar`, `com.miui.personalassistant`). Unused targets stay silently inactive.
  - **64,357 / 65,124** strings (**98.82%**), **1,569 / 1,570** plurals (**99.94%**), **468 / 468** arrays (**100%**) — backed by **45,157** unique entries in the master translation memory.
- **100% Systemless & Reversible:** Leaves `super.img`, `system`, `product`, `vbmeta`, and stock APK signatures untouched. Disable or uninstall anytime from your root manager.
- **Metamodule-Free KernelSU-Next Support:** Includes a built-in isolated (`--make-rprivate`) magic-mount fallback in `post-fs-data.sh`, so it works out of the box even on KernelSU-Next setups without an extra metamodule.
- **Camera (`MiuiCamera`) Add-on:** Optional `56 KB` **LSPosed / Vector** module that injects **3,052 strings + 29 plurals** at runtime without modifying or re-signing the stock camera APK.

---

## Downloads

| File | Description | Required? |
| :--- | :--- | :--- |
| [`dist/HyperOS4_Kurmanji_Universal.zip`](dist/HyperOS4_Kurmanji_Universal.zip) | Main system language pack (**v4.2**, 47 RRO APKs, Android 13–17 / HyperOS 1–4) | **Yes** |
| [`dist/KurmanjiCamera_LSPosed.apk`](dist/KurmanjiCamera_LSPosed.apk) | MiuiCamera Kurmanji add-on (requires LSPosed / Vector) | Optional |
| [`review_kurmanji.html`](review_kurmanji.html) | Offline translation review & editing panel (`67,008` rows) | For contributors |

---

## Installation Guide (All Supported Devices)

### Requirements
- A **rooted** Xiaomi, Redmi, or POCO device with an unlocked bootloader (Android 13–17 · HyperOS 1–4).
- Supported root managers: **Magisk (v20.4+)**, **KernelSU**, **KernelSU-Next** *(with or without a metamodule)*, **APatch**.
- *(Note: Devices with a locked bootloader / without root cannot install system overlays due to Android Verified Boot.)*

---

### 1. Install the Main Language Module

#### Option A — Directly on Your Phone (Magisk / KernelSU / KernelSU-Next / APatch)
1. Download [`dist/HyperOS4_Kurmanji_Universal.zip`](dist/HyperOS4_Kurmanji_Universal.zip) to your device.
2. Open your root manager:
   - **Magisk:** *Modules* → *Install from storage* → select `HyperOS4_Kurmanji_Universal.zip`.
   - **KernelSU / KernelSU-Next:** *Modules* → *Install* → select `HyperOS4_Kurmanji_Universal.zip`.
   - **APatch:** *APModule* → *Install* → select `HyperOS4_Kurmanji_Universal.zip`.
3. **Reboot** your device.
4. Go to **Settings → Additional settings → Languages & input → Languages** and select **`Kurdî (Kurmancî)`**.

#### Option B — From PC via ADB
```bash
# 1. Push the module to your device
adb push dist/HyperOS4_Kurmanji_Universal.zip /data/local/tmp/

# 2. Install using your root manager:
# KernelSU / KernelSU-Next:
adb shell "su -c '/data/adb/ksu/bin/ksud module install /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# Magisk:
adb shell "su -c 'magisk --install-module /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# APatch:
adb shell "su -c '/data/adb/ap/bin/apd module install /data/local/tmp/HyperOS4_Kurmanji_Universal.zip'"

# 3. Clean up and reboot
adb shell "rm -f /data/local/tmp/HyperOS4_Kurmanji_Universal.zip"
adb reboot
```

#### Verify Active Overlays (Optional)
```bash
adb shell "cmd overlay list | grep org.kurmanji"
```
All packages present on your device should be listed as **`[x]`** (enabled).

---

### 2. Install the MiuiCamera Kurmanji Add-on (Optional)

Stock Xiaomi/POCO `MiuiCamera.apk` restricts text RRO overlays via its `<overlayable>` policy. If you have **LSPosed** or **Vector** (Zygisk) installed:

1. Install [`dist/KurmanjiCamera_LSPosed.apk`](dist/KurmanjiCamera_LSPosed.apk) as a regular APK (`adb install -r dist/KurmanjiCamera_LSPosed.apk`).
2. Open **LSPosed / Vector Manager** → **Modules** → enable **Kurdî Kamera (HyperOS 4)**.
3. Ensure **Camera** (`com.android.camera`) is checked in the scope *(recommended automatically)*.
4. Force-close and reopen the Camera app *(no reboot required)*.

> The add-on only activates when the system language is `ku`; switching to English or Turkish automatically restores the original camera language.

---

### 3. Note on Third-Party Apps (WhatsApp, etc.)

- Apps on Google Play that include Kurmanji (`values-ku`) translations will automatically switch to Kurmanji.
- Apps like **WhatsApp** use proprietary binary language packs (`.pack`/`.spo`) and cannot be localized via RRO. You can pin any individual app to another language via Android's **Settings → Apps → App languages**, or via ADB:
  ```bash
  adb shell cmd locale set-app-locales com.whatsapp --locales en-US
  ```

---

### 4. Uninstall

1. Switch the system language back to English or another language in **Settings → Languages**.
2. Remove **HyperOS Kurmanji Language Pack** from Magisk / KernelSU / APatch (and uninstall **Kurdî Kamera** if installed).
3. Reboot — your device returns 100% to stock state.

---

## How to Contribute (Human Translation)

You do **not** need to know how to code to help improve the Kurmanji translations!

1. Download **[`review_kurmanji.html`](review_kurmanji.html)** and open it offline in any browser (PC or phone).
2. Browse by app/package or search for any word, and edit the Kurmanji column directly.
3. Click **"Değişiklikleri İndir (`edits.json`)"** to export your changes as a small JSON file.
4. Share `edits.json` via a **GitHub Issue** or **Pull Request**.

See **[CONTRIBUTING.md](CONTRIBUTING.md)** ([Kurmancî](CONTRIBUTING.ku.md) · [Türkçe](CONTRIBUTING.tr.md)) for full guidelines, glossary standards, and developer build steps.

---

## Building from Source

### Prerequisites
- **Python 3.10+**, **Java JDK 17+** (`javac`, `keytool`)
- **Android SDK `build-tools` 34/35+** (`aapt2`, `d8`, `zipalign`, `apksigner`) and `platforms/android-35/android.jar`

```bash
# 1. Apply volunteer edits (optional)
python scripts/apply_edits.py edits.json

# 2. Generate Android values-ku XML files
python scripts/json_to_xml.py --values-dir values-ku

# 3. Compile & sign static RRO overlays (auto-generates local keystore if absent)
python scripts/build_overlays.py \
  --config config/packages_hyperos4.json \
  --out-dir dist/overlays_hyperos4 \
  --min-sdk 33

# 4. Package universal Magisk / KernelSU / APatch ZIP
python scripts/build_universal_module.py \
  --overlays-dir dist/overlays_hyperos4 \
  --version 4.2 \
  --version-code 420 \
  --out dist/HyperOS4_Kurmanji_Universal.zip

# 5. Build MiuiCamera LSPosed/Vector APK
python scripts/build_camera_xposed.py

# 6. Rebuild offline review panel
python scripts/build_review_page.py
```

---

## License

All scripts, translation data, and tooling in this repository are released under the **MIT License** ([LICENSE](LICENSE)). No proprietary Xiaomi, Google, or Android system APKs are included in this repository.
