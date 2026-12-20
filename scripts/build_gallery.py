#!/usr/bin/env python3
"""Builds the static HTML gallery of ornaments from catalog.json.
Собирает статическую HTML-галерею орнаментов из catalog.json.

    python scripts/build_gallery.py

Output: gallery/index.html + gallery/thumbs/*.webp. The page is bilingual:
English by default, Russian by the switch at the top (or #lang=ru).
English texts live in gallery/en.json (keys are the Russian strings of
catalog.json); anything missing falls back to Russian and is listed when the
script runs. catalog.json itself is never changed. Needs Pillow.
"""
import json
import sys
from pathlib import Path

from PIL import Image

SKILL = Path(__file__).resolve().parent.parent
ORN = SKILL / "assets" / "ornaments"
OUT = SKILL / "gallery"
THUMBS = OUT / "thumbs"
EN_FILE = OUT / "en.json"
THUMB_PX = 640  # long side of a thumbnail

# Short Russian role labels (singular, plural); new roles fall back to catalog.json.
ROLE_LABELS_RU = {
    "headpiece": ("Заставка", "Заставки"),
    "band": ("Полоса", "Полосы"),
    "border": ("Бордюр", "Бордюры"),
    "initial": ("Буквица", "Буквицы"),
    "tailpiece": ("Концовка", "Концовки"),
    "cross": ("Крест, разделитель", "Кресты и разделители"),
    "vignette": ("Виньетка", "Виньетки"),
    "frame": ("Рамка", "Рамки"),
    "corner": ("Угольник", "Угольники"),
    "background": ("Фон-плитка", "Фоны"),
}

missing = set()


def role_ru(key, roles):
    if key in ROLE_LABELS_RU:
        return list(ROLE_LABELS_RU[key])
    text = roles.get(key, key).split(" (")[0].split(":")[0].capitalize()
    return [text, text]


def tr(en_map, ru):
    """English for a Russian catalog string, or the Russian itself (noted as missing)."""
    if not ru:
        return ru
    if ru in en_map:
        return en_map[ru]
    missing.add(ru)
    return ru


def make_thumb(src: Path, name: str) -> str:
    dst = THUMBS / f"{name}.webp"
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        im = Image.open(src)
        im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
        im.thumbnail((THUMB_PX, THUMB_PX), Image.LANCZOS)
        im.save(dst, "WEBP", quality=82, method=4)
    return f"thumbs/{dst.name}"


def asset(rel: str) -> str:
    """Path to a skill file relative to gallery/."""
    return "../assets/ornaments/" + rel


def build_item(o, cat, en):
    text, motifs = en.get("text", {}), en.get("motifs", {})
    item = {
        "id": o["id"],
        "role": o["role"],
        "roles": [o["role"]] + list(o.get("also_roles", [])),
        "style": o.get("style"),
        "letter": o.get("letter"),
        "motifs": {"ru": o.get("motifs", []), "en": [tr(motifs, m) for m in o.get("motifs", [])]},
        "size": o.get("size_px"),
        "tile": bool(o.get("tile")),
        "source": o.get("source"),
        "folio": o.get("folio"),
        "layers": [],
        "kit": None,
    }
    for key in ("description", "use", "note"):
        ru = o.get(key, "")
        item[key] = {"ru": ru, "en": tr(text, ru)}
    if o.get("kit"):
        kit_dir = ORN / o["kit"]
        kit = json.loads((kit_dir / "kit.json").read_text(encoding="utf-8"))
        files = kit.get("files", {})
        item["thumb"] = make_thumb(kit_dir / "preview.png", o["id"])
        parts = [("preview", "preview.png"), ("rapport", files.get("rapport")),
                 ("start", files.get("start")), ("end", files.get("end"))]
        item["layers"] = [{"key": k, "src": asset(f"{o['kit']}/{f}")} for k, f in parts if f]
        item["kit"] = f"assets/ornaments/{o['kit']}/"
    else:
        item["thumb"] = make_thumb(ORN / o["file"], o["id"])
        layers = o.get("layers") or {"svezhiy": o["file"]}
        item["layers"] = [{"key": k, "src": asset(f)} for k, f in layers.items()]
    return item


def main():
    cat = json.loads((ORN / "catalog.json").read_text(encoding="utf-8"))
    en = json.loads(EN_FILE.read_text(encoding="utf-8")) if EN_FILE.exists() else {}
    THUMBS.mkdir(parents=True, exist_ok=True)
    items = [build_item(o, cat, en) for o in cat["ornaments"]]

    roles_used = [r for r in cat["roles"] if any(r in i["roles"] for i in items)]
    roles = []
    for r in roles_used:
        ru = role_ru(r, cat["roles"])
        if r not in en.get("roles", {}):
            missing.add(f"role {r}")
        roles.append({"key": r, "ru": ru, "en": en.get("roles", {}).get(r, ru)})
    styles = []
    for k, v in cat["styles"].items():
        ru = {"name": v.get("name_ru", k), "look": v.get("look", ""),
              "era": v.get("era", ""), "note": v.get("note", "")}
        if k not in en.get("styles", {}):
            missing.add(f"style {k}")
        styles.append({"key": k, "ru": ru, "en": {**ru, **en.get("styles", {}).get(k, {})}})
    sources = {}
    for k, v in cat["sources"].items():
        if k not in en.get("sources", {}):
            missing.add(f"source {k}")
        sources[k] = {"ru": v, "en": {**v, **en.get("sources", {}).get(k, {})}}
    data = {"items": items, "roles": roles, "styles": styles, "sources": sources}
    page = TEMPLATE.replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(f"gallery/index.html: {len(items)} ornaments, {len(roles)} roles, {len(styles)} styles")
    if missing:
        print(f"No English yet for {len(missing)} strings (shown in Russian); add them to gallery/en.json:")
        for m in sorted(missing):
            print("  -", m)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lychnos — Byzantine ornament gallery</title>
<style>
@font-face{font-family:"EB Garamond";src:url("../fonts/EBGaramond-Regular.ttf")}
@font-face{font-family:"EB Garamond";font-style:italic;src:url("../fonts/EBGaramond-Italic.ttf")}
:root{--perg:#E1D4BB;--paper:#F3EADA;--ink:#2B2118;--muted:#6E5E4B;--cinnabar:#A8321E;--gold:#B8892E;--lapis:#1F3F7A;--line:#CDBB98}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.5 "EB Garamond",Georgia,serif}
header{padding:32px 24px 12px;max-width:1280px;margin:auto;position:relative}
h1{margin:0;font-weight:400;font-size:40px;letter-spacing:.02em}
h1 b{color:var(--cinnabar);font-weight:400}
.lead{color:var(--muted);max-width:760px;margin:6px 0 0}
.lang{position:absolute;top:28px;right:24px;display:flex;border:1px solid var(--line);border-radius:999px;overflow:hidden}
.lang button{font:inherit;font-size:15px;border:none;background:#fff8ec;color:var(--ink);padding:4px 14px;cursor:pointer}
.lang button[aria-pressed=true]{background:var(--cinnabar);color:#fff}
.bar{position:sticky;top:0;z-index:5;background:rgba(243,234,218,.96);border-bottom:1px solid var(--line);backdrop-filter:blur(4px)}
.bar-in{max-width:1280px;margin:auto;padding:10px 24px;display:grid;gap:6px}
.row{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.row span.lbl{width:64px;color:var(--muted);font-style:italic}
.chip{border:1px solid var(--line);background:#fff8ec;border-radius:999px;padding:3px 12px;font:inherit;font-size:15px;cursor:pointer;color:var(--ink)}
.chip small{color:var(--muted);margin-left:4px}
.chip[aria-pressed=true]{background:var(--lapis);border-color:var(--lapis);color:#fff}
.chip[aria-pressed=true] small{color:#cfd8ee}
.chip:disabled{opacity:.4;cursor:default}
input[type=search]{font:inherit;font-size:15px;padding:3px 12px;border:1px solid var(--line);border-radius:999px;background:#fff8ec;min-width:340px;max-width:100%}
main{max-width:1280px;margin:auto;padding:8px 24px 60px}
section h2{font-weight:400;font-size:28px;margin:28px 0 0;color:var(--cinnabar)}
section .era{color:var(--muted);margin:0 0 12px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:16px}
.card{background:#fffaf1;border:1px solid var(--line);border-radius:6px;overflow:hidden;cursor:pointer;display:flex;flex-direction:column;text-align:left;padding:0;font:inherit;color:inherit}
.card:hover,.card:focus-visible{box-shadow:0 4px 16px rgba(60,40,10,.18);outline:none;border-color:var(--gold)}
.thumb{height:190px;background:var(--perg);display:flex;align-items:center;justify-content:center;padding:10px}
.thumb img{max-width:100%;max-height:100%;object-fit:contain}
.thumb.tile{background-size:50% auto;background-repeat:repeat}
.meta{padding:8px 12px 10px}
.meta b{font-weight:600}
.meta div{color:var(--muted);font-size:15px}
.empty{color:var(--muted);font-style:italic;padding:40px 0}
dialog{border:none;border-radius:8px;padding:0;max-width:min(1180px,96vw);width:100%;background:var(--paper);color:var(--ink)}
dialog::backdrop{background:rgba(30,20,10,.6)}
.dlg{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(280px,1fr)}
.view{background:var(--perg);display:flex;align-items:center;justify-content:center;min-height:420px;max-height:84vh;padding:16px;position:relative}
.view img{max-width:100%;max-height:80vh;object-fit:contain}
.view.checker{background:repeating-conic-gradient(#ddd 0 25%,#fff 0 50%) 0 0/20px 20px}
.view.dark{background:#1b1b22}
.view.tile img{display:none}
.info{padding:20px 22px;overflow:auto;max-height:84vh}
.info h3{margin:0;font-weight:400;font-size:28px}
.info .sub{color:var(--muted);margin:0 0 10px}
.info dl{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:12px 0}
.info dt{color:var(--muted);font-style:italic}
.info dd{margin:0}
.info a{color:var(--lapis)}
.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.tabs span{color:var(--muted);font-style:italic}
.close{position:absolute;top:8px;right:10px;font-size:26px;background:none;border:none;cursor:pointer;color:var(--ink)}
.note{background:#fff3df;border-left:3px solid var(--gold);padding:6px 10px;font-size:15px}
footer{max-width:1280px;margin:auto;padding:0 24px 40px;color:var(--muted);font-size:15px}
@media (max-width:760px){.dlg{grid-template-columns:1fr}.view{min-height:260px}.lang{position:static;display:inline-flex;margin-top:10px}}
</style>
</head>
<body>
<header>
  <h1><b>Λύχνος</b> · Lychnos</h1>
  <p class="lead" data-t="lead"></p>
  <div class="lang" role="group" aria-label="Language / Язык">
    <button type="button" data-lang="en">English</button><button type="button" data-lang="ru">Русский</button>
  </div>
</header>
<div class="bar"><div class="bar-in">
  <div class="row" id="roles"><span class="lbl" data-t="role"></span></div>
  <div class="row" id="styles"><span class="lbl" data-t="style"></span></div>
  <div class="row"><span class="lbl" data-t="search"></span><input type="search" id="q"><span id="count" style="color:var(--muted)"></span></div>
</div></div>
<main id="main"></main>
<footer data-t="footer"></footer>

<dialog id="dlg"><div class="dlg">
  <div class="view" id="view"><img id="big" alt=""></div>
  <div class="info" id="info"></div>
</div><button class="close" id="close">×</button></dialog>

<script>
const D = /*DATA*/;
const UI = {
  en: {
    title: "Lychnos — Byzantine ornament gallery",
    lead: "A gallery of authentic Byzantine ornament from manuscripts and mosaics, cleaned and refreshed for Orthodox print and websites. Pick a role on the page and a style, then click an element to see it large, with all its layers and its source.",
    role: "Role", style: "Style", search: "Search", all: "all", of: "of",
    placeholder: "motif, manuscript, folio: “birds”, “1208”, “55r”",
    empty: "Nothing found. Remove one of the filters.",
    footer: "This page is built from <code>assets/ornaments/catalog.json</code> by <code>scripts/build_gallery.py</code>. The source of every element is given on its card.",
    close: "Close", fol: "fol.", bg: "background:", perg: "parchment", checker: "transparency", dark: "dark", tiled: "as a tile",
    dRole: "Role", dMotifs: "Motifs", dUse: "Use", dSource: "Source", dPhoto: "Photo", dSize: "Size", dSkill: "In the skill", dKit: "kit", dDownload: "Download",
    original: "view the original", c: "",
    layers: {svezhiy: "Fresh colours", chistyj: "Original colours (cleaned only)", kraski: "Pigment map", "bez-fona": "Without ground",
             preview: "Assembled example", rapport: "Repeat", start: "Start", end: "End"}
  },
  ru: {
    title: "Lychnos — галерея византийского орнамента",
    lead: "Галерея подлинного византийского орнамента из рукописей и мозаик, расчищенного и освежённого для православных изданий и сайтов. Выберите роль на странице и стиль, нажмите на элемент, чтобы увидеть его крупно, все слои и источник.",
    role: "Роль", style: "Стиль", search: "Поиск", all: "все", of: "из",
    placeholder: "мотив, рукопись, лист: «птицы», «1208», «55r»",
    empty: "Ничего не нашлось. Снимите один из фильтров.",
    footer: "Страница собрана из <code>assets/ornaments/catalog.json</code> скриптом <code>scripts/build_gallery.py</code>. Источники указаны в карточке каждого элемента.",
    close: "Закрыть", fol: "л.", bg: "фон:", perg: "пергамен", checker: "прозрачность", dark: "тёмный", tiled: "плиткой",
    dRole: "Роль", dMotifs: "Мотивы", dUse: "Применение", dSource: "Источник", dPhoto: "Фото", dSize: "Размер", dSkill: "В скилле", dKit: "набор", dDownload: "Скачать",
    original: "открыть оригинал", c: " в.",
    layers: {svezhiy: "Свежие краски", chistyj: "Подлинные краски (только расчистка)", kraski: "Карта красок", "bez-fona": "Без фона",
             preview: "Пример сборки", rapport: "Раппорт", start: "Начало", end: "Конец"}
  }
};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const state = {role: null, style: null, q: "", lang: "en", open: null};
const T = () => UI[state.lang];
const L = v => v && typeof v === "object" && !Array.isArray(v) ? (v[state.lang] ?? v.ru) : v;
const styleOf = k => { const s = D.styles.find(s => s.key === k); return s ? L(s) : {name: k}; };
const roleOf = (k, plural) => { const r = D.roles.find(r => r.key === k); return r ? L(r)[plural ? 1 : 0] : k; };
const srcOf = k => L(D.sources[k] || {ru: {}, en: {}});
const layerLabel = k => T().layers[k] || k;
const title = it => roleOf(it.role) + (it.letter ? " " + it.letter : "");
const srcLine = it => esc(srcOf(it.source).short || it.source) + (it.folio ? ", " + T().fol + " " + esc(it.folio) : "");

function matches(it, ignore) {
  if (ignore !== "role" && state.role && !it.roles.includes(state.role)) return false;
  if (ignore !== "style" && state.style && it.style !== state.style) return false;
  if (state.q) {
    // search both languages so a query works whichever language is shown
    const hay = [it.id, it.letter, it.folio, it.description.ru, it.description.en, it.use.ru, it.use.en,
      it.motifs.ru.join(" "), it.motifs.en.join(" "), srcOf(it.source).short, D.sources[it.source]?.ru.short,
      ...["ru", "en"].flatMap(l => [D.styles.find(s => s.key === it.style)?.[l].name,
        ...it.roles.map(r => D.roles.find(x => x.key === r)?.[l].join(" "))])].join(" ").toLowerCase();
    if (!state.q.split(/\s+/).every(w => hay.includes(w))) return false;
  }
  return true;
}
function chips(box, list, key, labelOf) {
  box.querySelectorAll("button").forEach(b => b.remove());
  const add = (val, label) => {
    const n = D.items.filter(it => matches(it, key) && (val === null ||
      (key === "role" ? it.roles.includes(val) : it.style === val))).length;
    const b = document.createElement("button");
    b.className = "chip"; b.type = "button";
    b.setAttribute("aria-pressed", state[key] === val);
    b.disabled = n === 0 && state[key] !== val;
    b.innerHTML = esc(label) + "<small>" + n + "</small>";
    b.addEventListener("click", () => { state[key] = state[key] === val ? null : val; render(); });
    box.appendChild(b);
  };
  add(null, T().all);
  list.forEach(x => add(x.key, labelOf(x)));
}
function card(it) {
  const b = document.createElement("button");
  b.className = "card"; b.type = "button";
  const tileStyle = it.tile ? ` tile" style="background-image:url('${esc(it.thumb)}')` : "";
  b.innerHTML = `<div class="thumb${tileStyle}">${it.tile ? "" : `<img loading="lazy" src="${esc(it.thumb)}" alt="">`}</div>
    <div class="meta"><b>${esc(title(it))}</b><div>${srcLine(it)}</div><div>${esc(L(it.motifs).slice(0,4).join(", "))}</div></div>`;
  b.addEventListener("click", () => openItem(it.id));
  return b;
}
function applyLang() {
  document.documentElement.lang = state.lang;
  document.title = T().title;
  document.querySelectorAll("[data-t]").forEach(el => el.innerHTML = T()[el.dataset.t]);
  document.querySelectorAll("[data-lang]").forEach(b => b.setAttribute("aria-pressed", b.dataset.lang === state.lang));
  $("#q").placeholder = T().placeholder;
  $("#close").setAttribute("aria-label", T().close);
}
function render() {
  applyLang();
  chips($("#roles"), D.roles, "role", r => L(r)[1]);
  chips($("#styles"), D.styles, "style", s => L(s).name);
  const main = $("#main"); main.innerHTML = "";
  const shown = D.items.filter(it => matches(it));
  $("#count").textContent = shown.length + " " + T().of + " " + D.items.length;
  for (const st of D.styles) {
    const its = shown.filter(it => it.style === st.key);
    if (!its.length) continue;
    const s = L(st);
    const sec = document.createElement("section");
    sec.innerHTML = `<h2>${esc(s.name)}</h2><p class="era">${esc(s.era)} · ${esc(s.look)}</p><div class="grid"></div>`;
    its.forEach(it => sec.querySelector(".grid").appendChild(card(it)));
    main.appendChild(sec);
  }
  if (!shown.length) main.innerHTML = `<p class="empty">${esc(T().empty)}</p>`;
  writeHash();
  if (state.open) openItem(state.open);
}
function writeHash() {
  const p = new URLSearchParams();
  if (state.lang !== "en") p.set("lang", state.lang);
  if (state.role) p.set("role", state.role);
  if (state.style) p.set("style", state.style);
  if (state.q) p.set("q", state.q);
  if (state.open) p.set("id", state.open);
  const h = p.toString();
  history.replaceState(null, "", h ? "#" + h : location.pathname + location.search);
}
function setView(it, src, bg) {
  const v = $("#view");
  v.className = "view" + (bg && bg !== "perg" ? " " + bg : "") + (it.tile && !bg ? " tile" : "");
  v.style.background = it.tile && !bg ? `url('${src}') 0 0/45% auto repeat` : "";
  $("#big").src = src;
}
function openItem(id) {
  const it = D.items.find(x => x.id === id); if (!it) return;
  const t = T(), src = srcOf(it.source), st = styleOf(it.style);
  let cur = it.layers[0].src, bg = null;
  const tabs = it.layers.map((l, i) => `<button class="chip" type="button" data-src="${esc(l.src)}" aria-pressed="${i === 0}">${esc(layerLabel(l.key))}</button>`).join("");
  const bgs = [["perg", t.perg], ["checker", t.checker], ["dark", t.dark]]
    .map(([k, l]) => `<button class="chip" type="button" data-bg="${k}">${esc(l)}</button>`).join("");
  const fol = it.folio ? ", " + t.fol + " " + esc(it.folio) : "";
  $("#info").innerHTML = `
    <h3>${esc(title(it))}</h3>
    <p class="sub">${esc(st.name)} · ${srcLine(it)}</p>
    <p>${esc(L(it.description))}</p>
    <div class="tabs">${tabs}</div>
    <div class="tabs"><span>${esc(t.bg)}</span>${bgs}${it.tile ? `<button class="chip" type="button" data-bg="">${esc(t.tiled)}</button>` : ""}</div>
    ${L(it.note) ? `<p class="note">${esc(L(it.note))}</p>` : ""}
    <dl>
      <dt>${t.dRole}</dt><dd>${esc(it.roles.map(r => roleOf(r)).join(", "))}</dd>
      <dt>${t.dMotifs}</dt><dd>${esc(L(it.motifs).join(", "))}</dd>
      ${L(it.use) ? `<dt>${t.dUse}</dt><dd>${esc(L(it.use))}</dd>` : ""}
      <dt>${t.dSource}</dt><dd>${esc(src.manuscript || src.monument || src.short || it.source)}${fol}<br>
        ${esc([src.century && src.century + (state.lang === "ru" ? t.c : ""), src.origin, src.repository].filter(Boolean).join(" · "))}
        ${src.url && /^https:\/\//.test(src.url) ? `<br><a href="${esc(src.url)}" target="_blank" rel="noopener">${esc(t.original)}</a>` : ""}</dd>
      ${src.photo ? `<dt>${t.dPhoto}</dt><dd>${esc(src.photo)}</dd>` : ""}
      ${it.size ? `<dt>${t.dSize}</dt><dd>${it.size[0]} × ${it.size[1]} px</dd>` : ""}
      <dt>${t.dSkill}</dt><dd><code>${esc(it.id)}</code>${it.kit ? `<br>${t.dKit}: <code>${esc(it.kit)}</code>` : ""}</dd>
      <dt>${t.dDownload}</dt><dd>${it.layers.map(l => `<a href="${esc(l.src)}" download>${esc(layerLabel(l.key).toLowerCase())}</a>`).join(" · ")}</dd>
    </dl>`;
  const info = $("#info");
  info.querySelectorAll("[data-src]").forEach(b => b.addEventListener("click", () => {
    info.querySelectorAll("[data-src]").forEach(x => x.setAttribute("aria-pressed", x === b));
    cur = b.dataset.src; setView(it, cur, bg);
  }));
  info.querySelectorAll("[data-bg]").forEach(b => b.addEventListener("click", () => {
    bg = b.dataset.bg || null; setView(it, cur, bg);
  }));
  setView(it, cur, bg);
  state.open = id; writeHash();
  if (!$("#dlg").open) $("#dlg").showModal();
}
$("#close").addEventListener("click", () => $("#dlg").close());
$("#dlg").addEventListener("click", e => { if (e.target === $("#dlg")) $("#dlg").close(); });
$("#dlg").addEventListener("close", () => { state.open = null; writeHash(); });
$("#q").addEventListener("input", e => { state.q = e.target.value.trim().toLowerCase(); render(); });
document.querySelectorAll("[data-lang]").forEach(b => b.addEventListener("click", () => {
  state.lang = b.dataset.lang;
  try { localStorage.setItem("lychnos-lang", state.lang); } catch (e) {}
  render();
}));

const p = new URLSearchParams(location.hash.slice(1));
let saved = null; try { saved = localStorage.getItem("lychnos-lang"); } catch (e) {}
state.lang = UI[p.get("lang")] ? p.get("lang") : (UI[saved] ? saved : "en");
state.role = p.get("role"); state.style = p.get("style"); state.q = (p.get("q") || "").toLowerCase();
state.open = D.items.some(x => x.id === p.get("id")) ? p.get("id") : null;
$("#q").value = state.q;
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    sys.exit(main())
