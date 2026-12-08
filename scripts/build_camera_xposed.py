#!/usr/bin/env python3
"""Build a standalone, zero-dependency LSPosed/Vector Xposed module APK for MiuiCamera Kurmanji."""

import json
import os
import shutil
import subprocess
import zipfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SDK_ROOT = os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk")
BUILD_TOOLS = os.path.join(SDK_ROOT, "build-tools", "35.0.0")
ANDROID_JAR = os.path.join(SDK_ROOT, "platforms", "android-35", "android.jar")
AAPT2 = os.path.join(BUILD_TOOLS, "aapt2.exe")
D8 = os.path.join(BUILD_TOOLS, "d8.bat")
ZIPALIGN = os.path.join(BUILD_TOOLS, "zipalign.exe")
APKSIGNER = os.path.join(BUILD_TOOLS, "apksigner.bat")
KEYSTORE = os.path.join(PROJECT_ROOT, "keys", "kurmanji_overlay.jks")
KEY_ALIAS = "kurmanji_rro"
KEY_PASS = "kurmanji2026"

STAGE_DIR = os.path.join(PROJECT_ROOT, "work", "camera_xposed")
OUT_APK = os.path.join(PROJECT_ROOT, "dist", "KurmanjiCamera_LSPosed.apk")


def tsv_escape(s):
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "").replace("\t", "\\t")


XPOSED_STUBS = {
    "de/robv/android/xposed/IXposedHookLoadPackage.java": """package de.robv.android.xposed;
import de.robv.android.xposed.callbacks.XC_LoadPackage;
public interface IXposedHookLoadPackage {
    void handleLoadPackage(XC_LoadPackage.LoadPackageParam lpparam) throws Throwable;
}
""",
    "de/robv/android/xposed/callbacks/XC_LoadPackage.java": """package de.robv.android.xposed.callbacks;
public abstract class XC_LoadPackage {
    public static final class LoadPackageParam {
        public String packageName;
        public String processName;
        public ClassLoader classLoader;
    }
}
""",
    "de/robv/android/xposed/XC_MethodHook.java": """package de.robv.android.xposed;
public abstract class XC_MethodHook {
    public class Unhook {}
    public static final class MethodHookParam {
        public Object thisObject;
        public Object[] args;
        public Object getResult() { return null; }
        public void setResult(Object result) {}
    }
    protected void beforeHookedMethod(MethodHookParam param) throws Throwable {}
    protected void afterHookedMethod(MethodHookParam param) throws Throwable {}
}
""",
    "de/robv/android/xposed/XposedBridge.java": """package de.robv.android.xposed;
public final class XposedBridge {
    public static void log(String text) {}
    public static void log(Throwable t) {}
}
""",
    "de/robv/android/xposed/XposedHelpers.java": """package de.robv.android.xposed;
public final class XposedHelpers {
    public static XC_MethodHook.Unhook findAndHookMethod(Class<?> clazz, String methodName, Object... parameterTypesAndCallback) { return null; }
    public static XC_MethodHook.Unhook findAndHookMethod(String className, ClassLoader classLoader, String methodName, Object... parameterTypesAndCallback) { return null; }
}
""",
}

CAMERA_HOOK_JAVA = r'''package org.kurmanji.hyperos4.camera;

import android.content.res.Configuration;
import android.content.res.Resources;
import android.content.res.TypedArray;
import android.os.LocaleList;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;

import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

public class CameraKuHook implements IXposedHookLoadPackage {
    private static final String TARGET_PKG = "com.android.camera";
    private static final String MISS = "\u0000MISS";
    private static final String[] PLURAL_MISS = new String[0];

    private static volatile boolean loaded = false;
    private static volatile boolean hooked = false;

    private static final HashMap<String, String> STRINGS = new HashMap<>(4096);
    private static final HashMap<String, String[]> PLURALS = new HashMap<>(64);
    private static final ConcurrentHashMap<Integer, String> ID_STR_CACHE = new ConcurrentHashMap<>(4096);
    private static final ConcurrentHashMap<Integer, String[]> ID_PLURAL_CACHE = new ConcurrentHashMap<>(64);

    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lpparam) throws Throwable {
        if (!TARGET_PKG.equals(lpparam.packageName)) {
            return;
        }
        ensureLoaded();
        if (STRINGS.isEmpty()) {
            XposedBridge.log("KurmanjiCamera: string table empty, skipping hooks");
            return;
        }
        installHooks();
    }

    private static synchronized void ensureLoaded() {
        if (loaded) return;
        loaded = true;
        ClassLoader cl = CameraKuHook.class.getClassLoader();
        if (cl == null) return;
        loadTsvStrings(cl, "assets/camera_ku_strings.tsv");
        loadTsvPlurals(cl, "assets/camera_ku_plurals.tsv");
        XposedBridge.log("KurmanjiCamera: loaded " + STRINGS.size() + " strings, " + PLURALS.size() + " plurals");
    }

    private static void loadTsvStrings(ClassLoader cl, String path) {
        try (InputStream is = cl.getResourceAsStream(path)) {
            if (is == null) return;
            BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8));
            String line;
            while ((line = br.readLine()) != null) {
                int tab = line.indexOf('\t');
                if (tab <= 0) continue;
                String key = line.substring(0, tab);
                String val = unescape(line.substring(tab + 1));
                STRINGS.put(key, val);
            }
        } catch (Throwable t) {
            XposedBridge.log(t);
        }
    }

    private static void loadTsvPlurals(ClassLoader cl, String path) {
        try (InputStream is = cl.getResourceAsStream(path)) {
            if (is == null) return;
            BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8));
            String line;
            while ((line = br.readLine()) != null) {
                int t1 = line.indexOf('\t');
                if (t1 <= 0) continue;
                int t2 = line.indexOf('\t', t1 + 1);
                if (t2 <= t1) continue;
                String key = line.substring(0, t1);
                String one = unescape(line.substring(t1 + 1, t2));
                String other = unescape(line.substring(t2 + 1));
                PLURALS.put(key, new String[]{one, other});
            }
        } catch (Throwable t) {
            XposedBridge.log(t);
        }
    }

    private static String unescape(String s) {
        if (s.indexOf('\\') < 0) return s;
        StringBuilder sb = new StringBuilder(s.length());
        int n = s.length();
        for (int i = 0; i < n; i++) {
            char c = s.charAt(i);
            if (c == '\\' && i + 1 < n) {
                char nxt = s.charAt(++i);
                if (nxt == 'n') sb.append('\n');
                else if (nxt == 't') sb.append('\t');
                else if (nxt == '\\') sb.append('\\');
                else sb.append(nxt);
            } else {
                sb.append(c);
            }
        }
        return sb.toString();
    }

    private static boolean isKurmanjiActive(Resources res) {
        try {
            if (res != null) {
                Configuration cfg = res.getConfiguration();
                if (cfg != null) {
                    LocaleList ll = cfg.getLocales();
                    if (ll != null && !ll.isEmpty()) {
                        Locale primary = ll.get(0);
                        if (primary != null) {
                            return "ku".equals(primary.getLanguage());
                        }
                    }
                }
            }
        } catch (Throwable ignored) {}
        Locale def = Locale.getDefault();
        return def != null && "ku".equals(def.getLanguage());
    }

    private static String resolveString(Resources res, int id) {
        if (res == null || (id >>> 24) != 0x7f) return null;
        if (!isKurmanjiActive(res)) return null;
        String cached = ID_STR_CACHE.get(id);
        if (cached != null) {
            return cached == MISS ? null : cached;
        }
        try {
            if (!"string".equals(res.getResourceTypeName(id))) {
                ID_STR_CACHE.put(id, MISS);
                return null;
            }
            String entry = res.getResourceEntryName(id);
            String val = STRINGS.get(entry);
            if (val != null) {
                ID_STR_CACHE.put(id, val);
                return val;
            }
            ID_STR_CACHE.put(id, MISS);
        } catch (Throwable ignored) {
            ID_STR_CACHE.put(id, MISS);
        }
        return null;
    }

    private static String resolvePlural(Resources res, int id, int quantity) {
        if (res == null || (id >>> 24) != 0x7f) return null;
        if (!isKurmanjiActive(res)) return null;
        String[] cached = ID_PLURAL_CACHE.get(id);
        if (cached == null) {
            try {
                if ("plurals".equals(res.getResourceTypeName(id))) {
                    String entry = res.getResourceEntryName(id);
                    String[] pair = PLURALS.get(entry);
                    cached = pair != null ? pair : PLURAL_MISS;
                } else {
                    cached = PLURAL_MISS;
                }
            } catch (Throwable ignored) {
                cached = PLURAL_MISS;
            }
            ID_PLURAL_CACHE.put(id, cached);
        }
        if (cached == PLURAL_MISS || cached.length < 2) return null;
        return (quantity == 1 && cached[0] != null && !cached[0].isEmpty()) ? cached[0] : cached[1];
    }

    private static synchronized void installHooks() {
        if (hooked) return;
        hooked = true;

        // 1. Resources.getText(int)
        XposedHelpers.findAndHookMethod(Resources.class, "getText", int.class, new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                String ku = resolveString((Resources) param.thisObject, (Integer) param.args[0]);
                if (ku != null) param.setResult(ku);
            }
        });

        // 2. Resources.getText(int, CharSequence)
        XposedHelpers.findAndHookMethod(Resources.class, "getText", int.class, CharSequence.class, new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                String ku = resolveString((Resources) param.thisObject, (Integer) param.args[0]);
                if (ku != null) param.setResult(ku);
            }
        });

        // 3. Resources.getString(int)
        XposedHelpers.findAndHookMethod(Resources.class, "getString", int.class, new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                String ku = resolveString((Resources) param.thisObject, (Integer) param.args[0]);
                if (ku != null) param.setResult(ku);
            }
        });

        // 4. Resources.getString(int, Object...)
        XposedHelpers.findAndHookMethod(Resources.class, "getString", int.class, Object[].class, new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                Resources res = (Resources) param.thisObject;
                String ku = resolveString(res, (Integer) param.args[0]);
                if (ku != null) {
                    try {
                        Object[] fmtArgs = (Object[]) param.args[1];
                        param.setResult(String.format(Locale.getDefault(), ku, fmtArgs));
                    } catch (Throwable ignored) {}
                }
            }
        });

        // 5. Resources.getQuantityText(int, int)
        XposedHelpers.findAndHookMethod(Resources.class, "getQuantityText", int.class, int.class, new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                String ku = resolvePlural((Resources) param.thisObject, (Integer) param.args[0], (Integer) param.args[1]);
                if (ku != null) param.setResult(ku);
            }
        });

        // 6. Resources.getQuantityString(int, int)
        XposedHelpers.findAndHookMethod(Resources.class, "getQuantityString", int.class, int.class, new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                String ku = resolvePlural((Resources) param.thisObject, (Integer) param.args[0], (Integer) param.args[1]);
                if (ku != null) param.setResult(ku);
            }
        });

        // 7. Resources.getQuantityString(int, int, Object...)
        XposedHelpers.findAndHookMethod(Resources.class, "getQuantityString", int.class, int.class, Object[].class, new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                String ku = resolvePlural((Resources) param.thisObject, (Integer) param.args[0], (Integer) param.args[1]);
                if (ku != null) {
                    try {
                        Object[] fmtArgs = (Object[]) param.args[2];
                        param.setResult(String.format(Locale.getDefault(), ku, fmtArgs));
                    } catch (Throwable ignored) {}
                }
            }
        });

        // 8. TypedArray.getText(int) & TypedArray.getString(int) for XML android:text="@string/..."
        XC_MethodHook taHook = new XC_MethodHook() {
            @Override
            protected void beforeHookedMethod(MethodHookParam param) {
                try {
                    TypedArray ta = (TypedArray) param.thisObject;
                    int idx = (Integer) param.args[0];
                    int resId = ta.getResourceId(idx, 0);
                    if (resId != 0) {
                        String ku = resolveString(ta.getResources(), resId);
                        if (ku != null) param.setResult(ku);
                    }
                } catch (Throwable ignored) {}
            }
        };
        XposedHelpers.findAndHookMethod(TypedArray.class, "getText", int.class, taHook);
        XposedHelpers.findAndHookMethod(TypedArray.class, "getString", int.class, taHook);
        XposedBridge.log("KurmanjiCamera: all hooks installed successfully!");
    }
}
'''


def main():
    if os.path.exists(STAGE_DIR):
        shutil.rmtree(STAGE_DIR)
    os.makedirs(STAGE_DIR, exist_ok=True)

    # 1. Export camera translations to TSV assets
    cam_tr_path = os.path.join(PROJECT_ROOT, "translations", "camera", "translated_ku.json")
    with open(cam_tr_path, encoding="utf-8") as f:
        cam_tr = json.load(f)

    assets_dir = os.path.join(STAGE_DIR, "assets")
    os.makedirs(assets_dir, exist_ok=True)
    with open(os.path.join(assets_dir, "xposed_init"), "w", encoding="utf-8", newline="\n") as f:
        f.write("org.kurmanji.hyperos4.camera.CameraKuHook\n")

    str_lines = []
    for k, v in cam_tr.get("strings", {}).items():
        if isinstance(v, str) and v.strip():
            str_lines.append(f"{k}\t{tsv_escape(v)}")
    with open(os.path.join(assets_dir, "camera_ku_strings.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(str_lines) + "\n")

    pl_lines = []
    for k, qmap in cam_tr.get("plurals", {}).items():
        if isinstance(qmap, dict) and "other" in qmap:
            one = qmap.get("one", qmap["other"])
            other = qmap["other"]
            pl_lines.append(f"{k}\t{tsv_escape(one)}\t{tsv_escape(other)}")
    with open(os.path.join(assets_dir, "camera_ku_plurals.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(pl_lines) + "\n")
    print(f"[ASSETS] Exported {len(str_lines)} camera strings, {len(pl_lines)} plurals")

    # 2. Write compileOnly Xposed stubs and CameraKuHook.java
    stub_src = os.path.join(STAGE_DIR, "stub_src")
    stub_cls = os.path.join(STAGE_DIR, "stub_cls")
    app_src = os.path.join(STAGE_DIR, "app_src")
    app_cls = os.path.join(STAGE_DIR, "app_cls")
    for d in (stub_src, stub_cls, app_src, app_cls):
        os.makedirs(d, exist_ok=True)

    stub_files = []
    for rel, code in XPOSED_STUBS.items():
        p = os.path.join(stub_src, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(code)
        stub_files.append(p)

    subprocess.run(["javac", "-source", "11", "-target", "11", "-d", stub_cls] + stub_files, check=True)

    hook_java_path = os.path.join(app_src, "org", "kurmanji", "hyperos4", "camera", "CameraKuHook.java")
    os.makedirs(os.path.dirname(hook_java_path), exist_ok=True)
    with open(hook_java_path, "w", encoding="utf-8") as f:
        f.write(CAMERA_HOOK_JAVA)

    cp = f"{ANDROID_JAR}{os.pathsep}{stub_cls}"
    subprocess.run(["javac", "-source", "11", "-target", "11", "-cp", cp, "-d", app_cls, hook_java_path], check=True)

    # Collect ONLY app classes (exclude Xposed stubs so runtime uses Vector/LSPosed's own API)
    class_files = []
    for root, _, files in os.walk(app_cls):
        for fn in files:
            if fn.endswith(".class"):
                class_files.append(os.path.join(root, fn))

    dex_dir = os.path.join(STAGE_DIR, "dex")
    os.makedirs(dex_dir, exist_ok=True)
    subprocess.run([D8, "--min-api", "33", "--lib", ANDROID_JAR, "--output", dex_dir] + class_files, check=True)
    print(f"[DEX] Compiled {len(class_files)} class files -> classes.dex")

    # 3. Create resources + AndroidManifest.xml
    res_dir = os.path.join(STAGE_DIR, "res")
    os.makedirs(os.path.join(res_dir, "values"), exist_ok=True)
    with open(os.path.join(res_dir, "values", "arrays.xml"), "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<resources>\n'
            '    <string-array name="xposed_scope">\n'
            '        <item>com.android.camera</item>\n'
            '    </string-array>\n'
            '</resources>\n'
        )

    manifest_path = os.path.join(STAGE_DIR, "AndroidManifest.xml")
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android"\n'
            '    package="org.kurmanji.hyperos4.camera"\n'
            '    android:versionCode="100"\n'
            '    android:versionName="1.0">\n'
            '    <application android:label="Kurdî Kamera (HyperOS 4)" android:allowBackup="false">\n'
            '        <meta-data android:name="xposedmodule" android:value="true" />\n'
            '        <meta-data android:name="xposeddescription" android:value="HyperOS 4 MiuiCamera Kurmancî dil paketi (3.052 metin + 29 çoğul)" />\n'
            '        <meta-data android:name="xposedminversion" android:value="82" />\n'
            '        <meta-data android:name="xposedscope" android:resource="@array/xposed_scope" />\n'
            '    </application>\n'
            '</manifest>\n'
        )

    compiled_flata = os.path.join(STAGE_DIR, "compiled.flata")
    base_apk = os.path.join(STAGE_DIR, "base_unpacked.apk")
    merged_apk = os.path.join(STAGE_DIR, "merged.apk")
    aligned_apk = os.path.join(STAGE_DIR, "aligned.apk")

    subprocess.run([AAPT2, "compile", "--dir", res_dir, "-o", compiled_flata], check=True)
    subprocess.run([
        AAPT2, "link",
        "-I", ANDROID_JAR,
        "--manifest", manifest_path,
        "--min-sdk-version", "33",
        "--target-sdk-version", "35",
        "-A", assets_dir,
        "-o", base_apk,
        compiled_flata,
    ], check=True)

    # Inject classes.dex into APK
    shutil.copy2(base_apk, merged_apk)
    with zipfile.ZipFile(merged_apk, "a", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(os.path.join(dex_dir, "classes.dex"), "classes.dex")

    subprocess.run([ZIPALIGN, "-f", "-p", "4", merged_apk, aligned_apk], check=True)
    os.makedirs(os.path.dirname(OUT_APK), exist_ok=True)
    subprocess.run([
        APKSIGNER, "sign",
        "--ks", KEYSTORE,
        "--ks-key-alias", KEY_ALIAS,
        "--ks-pass", f"pass:{KEY_PASS}",
        "--key-pass", f"pass:{KEY_PASS}",
        "--v1-signing-enabled", "true",
        "--v2-signing-enabled", "true",
        "--v3-signing-enabled", "true",
        "--out", OUT_APK,
        aligned_apk,
    ], check=True)

    sz_kb = os.path.getsize(OUT_APK) / 1024
    print(f"[OK] Built signed LSPosed/Vector module -> {OUT_APK} ({sz_kb:.1f} KiB)")


if __name__ == "__main__":
    main()
