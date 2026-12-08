#!/usr/bin/env python3
"""Generate an interactive offline HTML review tool (review_kurmanji.html) in Turkish."""

import json
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRANS_ROOT = os.path.join(PROJECT_ROOT, "translations")
OUT_HTML = os.path.join(PROJECT_ROOT, "review_kurmanji.html")
PACKAGES_ALL_JSON = os.path.join(PROJECT_ROOT, "config/packages_all.json")


def load_pkg_labels():
    labels = {}
    if os.path.isfile(PACKAGES_ALL_JSON):
        with open(PACKAGES_ALL_JSON, encoding="utf-8") as f:
            cfg = json.load(f)
        for plist in cfg.values():
            for pkg in plist:
                labels[pkg["key"]] = pkg["label"]
    if not labels:
        labels = {
            "settings": "Ayarlar (Settings)",
            "systemui": "Durum Çubuğu & Kilit Ekranı (SystemUI)",
            "systemui_plugin": "Kontrol Merkezi & Ses (SystemUI Plugin)",
            "miui_home": "Ana Ekran / Başlatıcı (MiuiHome)",
            "framework_res": "Android Çekirdek (framework-res)",
            "framework_ext_res": "HyperOS Çekirdek (framework-ext-res)",
            "miuisystem": "HyperOS Sistem (miuisystem)",
        }
    return labels


PKG_LABELS = load_pkg_labels()

# Highlight common everyday UI terms (matched by EN lowercase)
FEATURED_EN = {
    "settings", "about phone", "wi-fi", "bluetooth", "mobile networks", "mobile data",
    "connection & sharing", "more connectivity options", "wallpaper & personalization",
    "home screen", "lock screen", "display & brightness", "display", "sound & vibration",
    "notifications & status bar", "notifications", "battery", "battery saver", "apps",
    "additional settings", "privacy", "security", "passwords & security", "fingerprints, face data, and screen lock",
    "accounts & sync", "location", "storage", "memory", "accessibility", "developer options",
    "languages & input", "date & time", "airplane mode", "hotspot", "portable hotspot",
    "flashlight", "screenshot", "screen recorder", "dark mode", "silent", "do not disturb",
    "auto-rotate", "power off", "reboot", "restart", "emergency", "cancel", "ok", "save",
    "delete", "remove", "edit", "search", "share", "copy", "paste", "allow", "deny",
    "turn on", "turn off", "connected", "disconnected", "charging", "always-on display",
    "control center", "status bar", "themes", "widgets", "system navigation", "gestures",
    "feedback", "help", "backup & restore", "factory reset", "sim cards & mobile networks",
}


def main():
    rows = []
    featured_seen = set()
    featured_sample = []

    for pkg_key, pkg_label in PKG_LABELS.items():
        src_p = os.path.join(TRANS_ROOT, pkg_key, "source.json")
        tr_p = os.path.join(TRANS_ROOT, pkg_key, "translated_ku.json")
        if not (os.path.isfile(src_p) and os.path.isfile(tr_p)):
            continue
        with open(src_p, encoding="utf-8") as f:
            src = json.load(f)
        with open(tr_p, encoding="utf-8") as f:
            tr = json.load(f)

        for name, item in src["strings"].items():
            ku = tr["strings"].get(name, "")
            if not ku:
                continue
            en = item["en"]
            tr_ref = item["tr"]
            en_low = en.strip().lower()
            is_feat = en_low in FEATURED_EN and en_low not in featured_seen
            if is_feat:
                featured_seen.add(en_low)
                featured_sample.append((pkg_key, name, tr_ref, en, ku))
            rows.append([pkg_key, "string", name, tr_ref, en, ku, 1 if is_feat else 0])

        for name, item in src["plurals"].items():
            qmap = tr["plurals"].get(name)
            if not qmap:
                continue
            tr_ref = json.dumps(item["tr"], ensure_ascii=False)
            en_ref = json.dumps(item["en"], ensure_ascii=False)
            ku_ref = json.dumps(qmap, ensure_ascii=False)
            rows.append([pkg_key, "plural", name, tr_ref, en_ref, ku_ref, 0])

        for name, item in src["arrays"].items():
            arr = tr["arrays"].get(name)
            if not arr:
                continue
            tr_ref = " | ".join(item["tr"]) if item["tr"] else ""
            en_ref = " | ".join(item["en"])
            ku_ref = " | ".join(arr)
            rows.append([pkg_key, "array", name, tr_ref, en_ref, ku_ref, 0])

    data_json = json.dumps({"labels": PKG_LABELS, "rows": rows}, ensure_ascii=False)
    # Prevent closing script tag inside JSON
    data_json = data_json.replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kurmancî Çeviri Kontrol Paneli</title>
<style>
  :root {{
    --bg: #0f172a; --card: #1e293b; --border: #334155;
    --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8;
    --ok: #22c55e; --edit: #f59e0b;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); }}
  header {{ position: sticky; top: 0; z-index: 10; background: #0b1220; border-bottom: 1px solid var(--border); padding: 14px 20px; }}
  h1 {{ margin: 0 0 10px 0; font-size: 18px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }}
  .controls {{ display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }}
  input, select, button {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 8px 12px; font-size: 14px;
  }}
  input {{ flex: 1; min-width: 240px; }}
  button {{ cursor: pointer; font-weight: 600; }}
  button.primary {{ background: #0284c7; border-color: #0284c7; }}
  button.primary:hover {{ background: #0369a1; }}
  button.warn {{ background: #b45309; border-color: #d97706; }}
  .tabs {{ display: flex; gap: 6px; flex-wrap: wrap; margin-top: 10px; }}
  .tab {{ padding: 6px 11px; border-radius: 999px; font-size: 13px; background: var(--card); border: 1px solid var(--border); cursor: pointer; }}
  .tab.active {{ background: var(--accent); color: #0f172a; border-color: var(--accent); font-weight: 700; }}
  .meta {{ padding: 10px 20px; color: var(--muted); font-size: 13px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }}
  table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
  th, td {{ border-bottom: 1px solid var(--border); padding: 9px 12px; text-align: left; vertical-align: top; word-wrap: break-word; font-size: 13.5px; }}
  th {{ background: #162033; color: var(--muted); font-weight: 600; position: sticky; top: 148px; }}
  tr:hover {{ background: rgba(56, 189, 248, 0.06); }}
  tr.edited {{ background: rgba(245, 158, 11, 0.12); }}
  .col-pkg {{ width: 14%; color: var(--muted); font-size: 12px; }}
  .col-tr {{ width: 27%; }}
  .col-en {{ width: 25%; color: #cbd5e1; }}
  .col-ku {{ width: 34%; }}
  .ku-input {{
    width: 100%; background: #0f172a; color: #f8fafc; border: 1px solid #334155;
    border-radius: 6px; padding: 6px 8px; font-size: 13.5px; font-family: inherit;
  }}
  .ku-input:focus {{ outline: none; border-color: var(--accent); }}
  .badge {{ display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 11px; background: #334155; color: #e2e8f0; margin-right: 4px; }}
  .key-name {{ font-family: monospace; font-size: 11px; color: #64748b; display: block; margin-top: 3px; }}
  .pager {{ display: flex; gap: 8px; align-items: center; }}
</style>
</head>
<body>
<header>
  <h1>
    <span>Kurmancî Çeviri Kontrol Paneli</span>
    <span style="font-size:13px;color:var(--muted)" id="editBadge">0 değişiklik yapıldı</span>
  </h1>
  <div class="controls">
    <input id="q" type="search" placeholder="Türkçe, İngilizce, Kurmancî veya anahtar ara (ör. Ayarlar, Pil, Mîheng, Dîmender)..." />
    <select id="typeFilter">
      <option value="all">Tüm Tipler</option>
      <option value="string">Sadece Metinler (string)</option>
      <option value="plural">Çoğul Yapılar (plural)</option>
      <option value="array">Diziler (array)</option>
      <option value="edited">Sadece Düzenlediklerim</option>
    </select>
    <button class="primary" onclick="exportEdits()">Değişiklikleri İndir (edits.json)</button>
  </div>
  <div class="tabs" id="tabs"></div>
</header>

<div class="meta">
  <div id="countInfo">Yükleniyor...</div>
  <div class="pager">
    <button onclick="prevPage()">← Önceki</button>
    <span id="pageInfo">1 / 1</span>
    <button onclick="nextPage()">Sonraki →</button>
  </div>
</div>

<table>
  <thead>
    <tr>
      <th class="col-pkg">Paket / Anahtar</th>
      <th class="col-tr">Türkçe (Xiaomi Referans)</th>
      <th class="col-en">İngilizce (Kaynak)</th>
      <th class="col-ku">Kurmancî Çeviri (Düzenlenebilir)</th>
    </tr>
  </thead>
  <tbody id="tbody"></tbody>
</table>

<script>
const DATA = {data_json};
const PAGE_SIZE = 100;
let currentTab = "featured";
let page = 0;
let filtered = [];
const edits = JSON.parse(localStorage.getItem("hyperos3_ku_edits") || "{{}}");

function rowKey(r) {{ return r[0] + "|" + r[1] + "|" + r[2]; }}

function buildTabs() {{
  const tabsEl = document.getElementById("tabs");
  const defs = [
    ["featured", "★ Öne Çıkan Ana Menüler"],
    ["all", "Tümü (" + DATA.rows.length.toLocaleString("tr-TR") + ")"],
  ];
  for (const [k, lbl] of Object.entries(DATA.labels)) {{
    const cnt = DATA.rows.filter(r => r[0] === k).length;
    defs.push([k, lbl.split(" (")[0] + " (" + cnt.toLocaleString("tr-TR") + ")"]);
  }}
  tabsEl.innerHTML = defs.map(([k, lbl]) =>
    `<div class="tab ${{k === currentTab ? 'active' : ''}}" onclick="setTab('${{k}}')">${{lbl}}</div>`
  ).join("");
}}

function setTab(t) {{
  currentTab = t;
  page = 0;
  buildTabs();
  applyFilter();
}}

function applyFilter() {{
  const q = document.getElementById("q").value.trim().toLowerCase();
  const tf = document.getElementById("typeFilter").value;
  filtered = DATA.rows.filter(r => {{
    if (currentTab === "featured" && !r[6]) return false;
    if (currentTab !== "all" && currentTab !== "featured" && r[0] !== currentTab) return false;
    const rk = rowKey(r);
    if (tf === "edited" && !(rk in edits)) return false;
    if (tf !== "all" && tf !== "edited" && r[1] !== tf) return false;
    if (!q) return true;
    const ku = (rk in edits ? edits[rk] : r[5]).toLowerCase();
    return r[2].toLowerCase().includes(q) || r[3].toLowerCase().includes(q) || r[4].toLowerCase().includes(q) || ku.includes(q);
  }});
  page = 0;
  render();
}}

function escHtml(s) {{
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}}

function onEdit(el, rk, orig) {{
  const v = el.value;
  if (v === orig) {{
    delete edits[rk];
    el.closest("tr").classList.remove("edited");
  }} else {{
    edits[rk] = v;
    el.closest("tr").classList.add("edited");
  }}
  localStorage.setItem("hyperos3_ku_edits", JSON.stringify(edits));
  updateEditBadge();
}}

function updateEditBadge() {{
  const n = Object.keys(edits).length;
  document.getElementById("editBadge").textContent = n + " değişiklik yapıldı";
}}

function render() {{
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  if (page >= totalPages) page = totalPages - 1;
  const slice = filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  document.getElementById("countInfo").textContent =
    filtered.length.toLocaleString("tr-TR") + " kayıt gösteriliyor";
  document.getElementById("pageInfo").textContent = (page + 1) + " / " + totalPages;

  const tb = document.getElementById("tbody");
  tb.innerHTML = slice.map(r => {{
    const rk = rowKey(r);
    const isEd = rk in edits;
    const kuVal = isEd ? edits[rk] : r[5];
    const safeRk = escHtml(rk).replace(/'/g, "&#39;");
    const safeOrig = escHtml(r[5]).replace(/'/g, "&#39;");
    return `<tr class="${{isEd ? 'edited' : ''}}">
      <td class="col-pkg"><span class="badge">${{r[1]}}</span>${{escHtml(r[0])}}<span class="key-name">${{escHtml(r[2])}}</span></td>
      <td class="col-tr">${{escHtml(r[3])}}</td>
      <td class="col-en">${{escHtml(r[4])}}</td>
      <td class="col-ku"><input class="ku-input" value="${{escHtml(kuVal)}}" oninput="onEdit(this, '${{safeRk}}', '${{safeOrig}}')" /></td>
    </tr>`;
  }}).join("");
  updateEditBadge();
}}

function prevPage() {{ if (page > 0) {{ page--; render(); window.scrollTo(0, 0); }} }}
function nextPage() {{
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  if (page + 1 < totalPages) {{ page++; render(); window.scrollTo(0, 0); }}
}}

function exportEdits() {{
  const blob = new Blob([JSON.stringify(edits, null, 2)], {{ type: "application/json" }});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "edits.json";
  a.click();
}}

document.getElementById("q").addEventListener("input", applyFilter);
document.getElementById("typeFilter").addEventListener("change", applyFilter);
buildTabs();
applyFilter();
</script>
</body>
</html>
"""
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Generated review page -> {OUT_HTML} ({os.path.getsize(OUT_HTML) / (1024*1024):.2f} MiB, {len(rows)} rows)")
    print("\n=== FEATURED CORE UI SAMPLE ===")
    for pkg, name, tr_ref, en, ku in sorted(featured_sample, key=lambda x: x[3].lower()):
        print(f"  {tr_ref:34s} | {en:30s} => {ku}")


if __name__ == "__main__":
    main()
