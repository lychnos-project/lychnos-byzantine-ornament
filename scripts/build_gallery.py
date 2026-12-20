#!/usr/bin/env python3
"""Собирает статическую HTML-галерею орнаментов из catalog.json.

    python scripts/build_gallery.py

Результат: gallery/index.html + gallery/thumbs/*.webp (миниатюры).
Страница открывается прямо с диска (file://) и на GitHub Pages; картинки
берутся из assets/ относительными ссылками, сам catalog.json не меняется.
Миниатюры пересоздаются только если исходник новее. Нужен Pillow.
"""
import html
import json
import sys
from pathlib import Path

from PIL import Image

SKILL = Path(__file__).resolve().parent.parent
ORN = SKILL / "assets" / "ornaments"
OUT = SKILL / "gallery"
THUMBS = OUT / "thumbs"
THUMB_PX = 640  # длинная сторона миниатюры

# Короткие подписи ролей; для новых ролей берётся текст из catalog.json.
ROLE_LABELS = {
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
LAYER_LABELS = {
    "svezhiy": "Свежие краски",
    "chistyj": "Подлинные краски (только расчистка)",
    "kraski": "Карта красок",
    "bez-fona": "Без фона",
}


def role_label(key, roles, plural=False):
    if key in ROLE_LABELS:
        return ROLE_LABELS[key][1 if plural else 0]
    text = roles.get(key, key)
    return text.split(" (")[0].split(":")[0].capitalize()


def make_thumb(src: Path, name: str) -> str:
    dst = THUMBS / f"{name}.webp"
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        im = Image.open(src)
        im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
        im.thumbnail((THUMB_PX, THUMB_PX), Image.LANCZOS)
        im.save(dst, "WEBP", quality=82, method=4)
    return f"thumbs/{dst.name}"


def asset(rel: str) -> str:
    """Путь к файлу скилла относительно gallery/."""
    return "../assets/ornaments/" + rel


def build_item(o, cat):
    roles = cat["roles"]
    src = cat["sources"].get(o.get("source"), {})
    item = {
        "id": o["id"],
        "role": o["role"],
        "roles": [o["role"]] + list(o.get("also_roles", [])),
        "style": o.get("style"),
        "motifs": o.get("motifs", []),
        "title": role_label(o["role"], roles) + (f" {o['letter']}" if o.get("letter") else ""),
        "description": o.get("description", ""),
        "use": o.get("use", ""),
        "note": o.get("note", ""),
        "size": o.get("size_px"),
        "tile": bool(o.get("tile")),
        "source_key": o.get("source"),
        "source_short": src.get("short", o.get("source", "")),
        "folio": o.get("folio"),
        "catalog_id": o.get("catalog_id"),
        "layers": [],
        "kit": None,
    }
    if o.get("kit"):
        kit_dir = ORN / o["kit"]
        kit = json.loads((kit_dir / "kit.json").read_text(encoding="utf-8"))
        files = kit.get("files", {})
        item["thumb"] = make_thumb(kit_dir / "preview.png", o["id"])
        item["main"] = asset(f"{o['kit']}/preview.png")
        parts = [("Пример сборки", "preview.png"), ("Раппорт", files.get("rapport")),
                 ("Начало", files.get("start")), ("Конец", files.get("end"))]
        item["layers"] = [{"label": lab, "src": asset(f"{o['kit']}/{f}")} for lab, f in parts if f]
        item["kit"] = {"path": f"assets/ornaments/{o['kit']}/", "ends": bool(files.get("start"))}
    else:
        item["thumb"] = make_thumb(ORN / o["file"], o["id"])
        item["main"] = asset(o["file"])
        layers = o.get("layers") or {"svezhiy": o["file"]}
        for key, f in layers.items():
            item["layers"].append({"label": LAYER_LABELS.get(key, key), "src": asset(f), "key": key})
    return item


def main():
    cat = json.loads((ORN / "catalog.json").read_text(encoding="utf-8"))
    THUMBS.mkdir(parents=True, exist_ok=True)
    items = [build_item(o, cat) for o in cat["ornaments"]]

    role_order = list(cat["roles"].keys())
    roles_used = [r for r in role_order if any(r in i["roles"] for i in items)]
    data = {
        "items": items,
        "roles": [{"key": r, "label": role_label(r, cat["roles"], plural=True), "one": role_label(r, cat["roles"]),
                   "hint": cat["roles"][r]} for r in roles_used],
        "styles": [{"key": k, "name": v.get("name_ru", k), "look": v.get("look", ""),
                    "era": v.get("era", ""), "note": v.get("note", "")}
                   for k, v in cat["styles"].items()],
        "sources": cat["sources"],
        "background": cat.get("page_background", "#E1D4BB"),
    }
    page = TEMPLATE.replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(f"gallery/index.html: {len(items)} орнаментов, {len(roles_used)} ролей, "
          f"{len(data['styles'])} стилей")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lychnos — галерея византийского орнамента</title>
<style>
@font-face{font-family:"EB Garamond";src:url("../fonts/EBGaramond-Regular.ttf")}
@font-face{font-family:"EB Garamond";font-style:italic;src:url("../fonts/EBGaramond-Italic.ttf")}
:root{--perg:#E1D4BB;--paper:#F3EADA;--ink:#2B2118;--muted:#6E5E4B;--cinnabar:#A8321E;--gold:#B8892E;--lapis:#1F3F7A;--line:#CDBB98}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.5 "EB Garamond",Georgia,serif}
header{padding:32px 24px 12px;max-width:1280px;margin:auto}
h1{margin:0;font-weight:400;font-size:40px;letter-spacing:.02em}
h1 b{color:var(--cinnabar);font-weight:400}
.lead{color:var(--muted);max-width:760px;margin:6px 0 0}
.bar{position:sticky;top:0;z-index:5;background:rgba(243,234,218,.96);border-bottom:1px solid var(--line);backdrop-filter:blur(4px)}
.bar-in{max-width:1280px;margin:auto;padding:10px 24px;display:grid;gap:6px}
.row{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.row span.lbl{width:64px;color:var(--muted);font-style:italic}
.chip{border:1px solid var(--line);background:#fff8ec;border-radius:999px;padding:3px 12px;font:inherit;font-size:15px;cursor:pointer;color:var(--ink)}
.chip small{color:var(--muted);margin-left:4px}
.chip[aria-pressed=true]{background:var(--lapis);border-color:var(--lapis);color:#fff}
.chip[aria-pressed=true] small{color:#cfd8ee}
.chip:disabled{opacity:.4;cursor:default}
input[type=search]{font:inherit;font-size:15px;padding:3px 12px;border:1px solid var(--line);border-radius:999px;background:#fff8ec;min-width:220px}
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
.close{position:absolute;top:8px;right:10px;font-size:26px;background:none;border:none;cursor:pointer;color:var(--ink)}
.note{background:#fff3df;border-left:3px solid var(--gold);padding:6px 10px;font-size:15px}
footer{max-width:1280px;margin:auto;padding:0 24px 40px;color:var(--muted);font-size:15px}
@media (max-width:760px){.dlg{grid-template-columns:1fr}.view{min-height:260px}}
</style>
</head>
<body>
<header>
  <h1><b>Λύχνος</b> · Lychnos</h1>
  <p class="lead">Галерея подлинного византийского орнамента из рукописей и мозаик, расчищенного и освежённого для православных изданий и сайтов. Выберите роль на странице и стиль, нажмите на элемент, чтобы увидеть его крупно, все слои и источник.</p>
</header>
<div class="bar"><div class="bar-in">
  <div class="row" id="roles"><span class="lbl">Роль</span></div>
  <div class="row" id="styles"><span class="lbl">Стиль</span></div>
  <div class="row"><span class="lbl">Поиск</span><input type="search" id="q" placeholder="мотив, рукопись, лист: «птицы», «1208», «55r»"><span id="count" style="color:var(--muted)"></span></div>
</div></div>
<main id="main"></main>
<footer>Страница собрана из <code>assets/ornaments/catalog.json</code> скриптом <code>scripts/build_gallery.py</code>. Источники указаны в карточке каждого элемента.</footer>

<dialog id="dlg"><div class="dlg">
  <div class="view" id="view"><img id="big" alt=""></div>
  <div class="info" id="info"></div>
</div><button class="close" id="close" aria-label="Закрыть">×</button></dialog>

<script>
const D = /*DATA*/;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const styleName = k => (D.styles.find(s => s.key === k) || {name: k}).name;
const roleLabel = k => (D.roles.find(r => r.key === k) || {one: k}).one;
const state = {role: null, style: null, q: ""};

function srcLine(it) {
  return esc(it.source_short) + (it.folio ? ", л. " + esc(it.folio) : "");
}
function matches(it, ignore) {
  if (ignore !== "role" && state.role && !it.roles.includes(state.role)) return false;
  if (ignore !== "style" && state.style && it.style !== state.style) return false;
  if (state.q) {
    const hay = [it.title, it.description, it.use, it.source_short, it.folio, it.motifs.join(" "),
      styleName(it.style), it.roles.map(roleLabel).join(" ")].join(" ").toLowerCase();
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
    b.addEventListener("click", () => { state[key] = state[key] === val ? null : val; render(true); });
    box.appendChild(b);
  };
  add(null, "все");
  list.forEach(x => add(x.key, labelOf(x)));
}
function card(it) {
  const b = document.createElement("button");
  b.className = "card"; b.type = "button";
  const tileStyle = it.tile ? ` tile" style="background-image:url('${esc(it.thumb)}')` : "";
  b.innerHTML = `<div class="thumb${tileStyle}">${it.tile ? "" : `<img loading="lazy" src="${esc(it.thumb)}" alt="">`}</div>
    <div class="meta"><b>${esc(it.title)}</b><div>${srcLine(it)}</div><div>${esc(it.motifs.slice(0,4).join(", "))}</div></div>`;
  b.addEventListener("click", () => openItem(it.id));
  return b;
}
function render(push) {
  chips($("#roles"), D.roles, "role", r => r.label);
  chips($("#styles"), D.styles, "style", s => s.name);
  const main = $("#main"); main.innerHTML = "";
  const shown = D.items.filter(it => matches(it));
  $("#count").textContent = shown.length + " из " + D.items.length;
  for (const st of D.styles) {
    const its = shown.filter(it => it.style === st.key);
    if (!its.length) continue;
    const sec = document.createElement("section");
    sec.innerHTML = `<h2>${esc(st.name)}</h2><p class="era">${esc(st.era)} · ${esc(st.look)}</p><div class="grid"></div>`;
    its.forEach(it => sec.querySelector(".grid").appendChild(card(it)));
    main.appendChild(sec);
  }
  if (!shown.length) main.innerHTML = '<p class="empty">Ничего не нашлось. Снимите один из фильтров.</p>';
  if (push) writeHash();
}
function writeHash(id) {
  const p = new URLSearchParams();
  if (state.role) p.set("role", state.role);
  if (state.style) p.set("style", state.style);
  if (state.q) p.set("q", state.q);
  if (id) p.set("id", id);
  history.replaceState(null, "", "#" + p.toString());
}
function setView(it, src, bg) {
  const v = $("#view");
  v.className = "view" + (bg && bg !== "perg" ? " " + bg : "") + (it.tile && !bg ? " tile" : "");
  v.style.background = it.tile && !bg ? `url('${src}') 0 0/45% auto repeat` : "";
  $("#big").src = src;
}
function openItem(id) {
  const it = D.items.find(x => x.id === id); if (!it) return;
  const src = D.sources[it.source_key] || {};
  let cur = it.layers[0].src, bg = null;
  const tabs = it.layers.map((l, i) => `<button class="chip" type="button" data-src="${esc(l.src)}" aria-pressed="${i === 0}">${esc(l.label)}</button>`).join("");
  const bgs = [["perg","пергамен"],["checker","прозрачность"],["dark","тёмный"]]
    .map(([k, l]) => `<button class="chip" type="button" data-bg="${k}">${l}</button>`).join("");
  $("#info").innerHTML = `
    <h3>${esc(it.title)}</h3>
    <p class="sub">${esc(styleName(it.style))} · ${srcLine(it)}</p>
    <p>${esc(it.description)}</p>
    <div class="tabs">${tabs}</div>
    <div class="tabs"><span style="color:var(--muted);font-style:italic">фон:</span>${bgs}${it.tile ? '<button class="chip" type="button" data-bg="">плиткой</button>' : ""}</div>
    ${it.note ? `<p class="note">${esc(it.note)}</p>` : ""}
    <dl>
      <dt>Роль</dt><dd>${esc(it.roles.map(roleLabel).join(", "))}</dd>
      <dt>Мотивы</dt><dd>${esc(it.motifs.join(", "))}</dd>
      ${it.use ? `<dt>Применение</dt><dd>${esc(it.use)}</dd>` : ""}
      <dt>Источник</dt><dd>${esc(src.manuscript || src.monument || it.source_short)}${it.folio ? ", л. " + esc(it.folio) : ""}<br>
        ${esc([src.century && src.century + " в.", src.origin, src.repository].filter(Boolean).join(" · "))}
        ${src.url && /^https:\/\//.test(src.url) ? `<br><a href="${esc(src.url)}" target="_blank" rel="noopener">открыть оригинал</a>` : ""}</dd>
      ${src.photo ? `<dt>Фото</dt><dd>${esc(src.photo)}</dd>` : ""}
      ${it.size ? `<dt>Размер</dt><dd>${it.size[0]} × ${it.size[1]} px</dd>` : ""}
      <dt>В скилле</dt><dd><code>${esc(it.id)}</code>${it.kit ? `<br>набор: <code>${esc(it.kit.path)}</code>` : ""}</dd>
      <dt>Скачать</dt><dd>${it.layers.map(l => `<a href="${esc(l.src)}" download>${esc(l.label.toLowerCase())}</a>`).join(" · ")}</dd>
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
  writeHash(id);
  if (!$("#dlg").open) $("#dlg").showModal();
}
$("#close").addEventListener("click", () => $("#dlg").close());
$("#dlg").addEventListener("click", e => { if (e.target === $("#dlg")) $("#dlg").close(); });
$("#dlg").addEventListener("close", () => writeHash());
$("#q").addEventListener("input", e => { state.q = e.target.value.trim().toLowerCase(); render(true); });

const p = new URLSearchParams(location.hash.slice(1));
state.role = p.get("role"); state.style = p.get("style"); state.q = (p.get("q") || "").toLowerCase();
$("#q").value = state.q;
render(false);
if (p.get("id")) openItem(p.get("id"));
</script>
</body>
</html>
"""

if __name__ == "__main__":
    sys.exit(main())
