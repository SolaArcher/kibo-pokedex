import json, re, os

with open(r"C:\Users\Sola\.gemini\antigravity\brain\a2ce1c78-b81e-4f05-85a2-b80a25cff8ec\scratch\bwiki_kibo.html", "r", encoding="utf-8") as f:
    raw = f.read()

# Reuse the sc2tc map from build_pokedex.py
with open(r"C:\Users\Sola\.gemini\antigravity\brain\a2ce1c78-b81e-4f05-85a2-b80a25cff8ec\scratch\build_pokedex.py", "r", encoding="utf-8") as f:
    bp_code = f.read()

ns = {}
exec(bp_code.split("def to_tc")[0] + "\ndef to_tc(s): return s.translate(sc2tc)\n", ns)
to_tc = ns["to_tc"]

extra_fix = {
    "託纳": "托納", "鬆野鹿": "松野鹿", "萤": "螢", "噼啪": "劈啪",
    "鳐": "鰩", "鸮": "鴞", "鲁": "魯", "鲨": "鯊", "角斗蜥": "角鬥蜥", "库": "庫"
}
def fix_tc(s):
    s = to_tc(s)
    for k, v in extra_fix.items():
        s = s.replace(k, v)
    return s

rows = re.split(r'<div class="rank-row">', raw)[1:]
chains = []
for block in rows:
    tokens = re.findall(
        r'data-e1="([^"]*)"\s+data-e2="([^"]*)".*?src="([^"]+)".*?<span class="kibo-name">([^<]+)</span><span class="kibo-number">([^<]+)</span>.*?<span class="rank-stage">([^<]+)</span>|<div class="rank-need">(.*?)</div></div>',
        block, re.S
    )
    chain = []
    for e1, e2, img, name, num, stage, need_html in tokens:
        if name:
            # dedupe consecutive identical
            if chain and chain[-1]["type"] == "kibo" and chain[-1]["num"] == num.strip() and chain[-1]["name"] == fix_tc(name.strip()):
                continue
            elem = [fix_tc(e1)] + ([fix_tc(e2)] if e2 else [])
            chain.append({
                "type": "kibo",
                "num": num.strip(),
                "name": fix_tc(name.strip()),
                "elem": elem,
                "stage": fix_tc(stage.strip()),
                "img": img.strip(),
            })
        elif need_html:
            need_txt = re.sub(r"<[^>]+>", " ", need_html)
            need_txt = re.sub(r"Lv\.\s*\d+", "", need_txt)
            need_txt = fix_tc(re.sub(r"\s+", " ", need_txt).strip(" 、,"))
            chain.append({"type": "need", "cond": need_txt})
    if chain:
        chains.append(chain)

hatch_only = ["導電螳", "雪球", "青華幼狐", "鷹嘴獸", "寶藍雛龍", "熾龍仔", "幼雷爪翼", "小雪狼"]
buy_item = ["霧黏蛙", "覆甲犰", "穿甲蜥", "赤晶甲", "咩嗚狼", "拉加野豬", "灼加野豬", "三角蜥", "影蝠", "幻蝶", "雷咚咚"]
main_story = ["灰葉苗雞", "菜雞", "烏爾"]
starters = ["小芽狐", "焰哞哞", "河狸仔"]

for c in chains:
    names = " ".join(x["name"] for x in c if x["type"] == "kibo")
    tags = []
    if any(k in names for k in starters):
        tags.append("starter")
    if any(k in names for k in hatch_only):
        tags.append("hatch")
    if any(k in names for k in buy_item):
        tags.append("item")
    if any(k in names for k in main_story):
        tags.append("story")
    c.append({"type": "meta", "tags": tags})

out_dir = r"C:\Users\Sola\.gemini\antigravity\scratch\kibo_pokedex"
os.makedirs(out_dir, exist_ok=True)
out_html = os.path.join(out_dir, "index.html")

html_template = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>《藍色星原：旅謠》圖鑑與養成攻略</title>
<style>
  :root {
    --bg: #0f172a; --card: #1e293b; --card2: #273449; --border: #334155;
    --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8; --gold: #f59e0b;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Microsoft JhengHei", "PingFang TC", sans-serif; background: var(--bg); color: var(--text); padding: 20px; }
  .wrap { max-width: 1280px; margin: 0 auto; }
  h1 { margin: 0 0 6px; font-size: 26px; background: linear-gradient(90deg, #38bdf8, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .sub { color: var(--muted); font-size: 13px; margin-bottom: 14px; }
  .main-tabs { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; border-bottom: 2px solid var(--border); padding-bottom: 12px; }
  .main-tab { padding: 10px 18px; border-radius: 10px; border: 1px solid var(--border); background: var(--card); color: #cbd5e1; cursor: pointer; font-size: 15px; font-weight: bold; transition: .15s; }
  .main-tab:hover { border-color: var(--accent); color: #fff; }
  .main-tab.active { background: linear-gradient(90deg, #0284c7, #2563eb); border-color: #38bdf8; color: #fff; box-shadow: 0 2px 10px rgba(2,132,199,0.35); }
  .rare-wrap { margin-bottom: 18px; }
  .rare-bar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
  .rare-bar-title { font-size: 13px; font-weight: bold; color: #94a3b8; }
  .rare-toggle { padding: 4px 10px; border-radius: 6px; border: 1px solid var(--border); background: var(--card); color: #cbd5e1; font-size: 12px; cursor: pointer; }
  .rare-toggle:hover { border-color: var(--accent); color: #fff; }
  .rare-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  @media (max-width: 720px) { .rare-grid { grid-template-columns: 1fr; } }
  .hidden { display: none !important; }
  .rare-box { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px; }
  .rare-box h3 { margin: 0 0 8px; font-size: 15px; color: #fde68a; }
  .rare-box p { margin: 0; font-size: 13px; line-height: 1.7; color: #cbd5e1; }
  .rare-box .rare-list { margin: 0; padding: 0; list-style: none; font-size: 13px; line-height: 1.65; color: #cbd5e1; display: flex; flex-direction: column; gap: 6px; }
  .rare-box .rare-note { display: block; font-size: 12px; color: #94a3b8; padding-left: 10px; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 16px; position: sticky; top: 0; background: rgba(15,23,42,0.95); padding: 10px 0; z-index: 10; border-bottom: 1px solid var(--border); }
  .controls input { padding: 8px 12px; border-radius: 8px; border: 1px solid var(--border); background: var(--card); color: var(--text); font-size: 14px; width: 220px; }
  .btn { padding: 7px 13px; border-radius: 8px; border: 1px solid var(--border); background: var(--card); color: var(--text); cursor: pointer; font-size: 13px; transition: .15s; }
  .btn:hover { border-color: var(--accent); }
  .btn.active { background: #0284c7; border-color: #38bdf8; color: #fff; font-weight: bold; }
  .stats { margin-left: auto; font-size: 13px; color: var(--muted); }
  .chain-list { display: flex; flex-direction: column; gap: 12px; }
  .chain-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }
  .chain-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
  .badge { font-size: 12px; padding: 2px 8px; border-radius: 999px; font-weight: bold; }
  .b-bond { background: #9d174d; color: #fce7f3; }
  .b-starter { background: #1d4ed8; color: #dbeafe; }
  .b-hatch { background: #4c1d95; color: #e9d5ff; }
  .b-item { background: #78350f; color: #fde68a; }
  .b-story { background: #064e3b; color: #a7f3d0; }
  .b-home { background: #0f766e; color: #ccfbf1; font-size: 13px; padding: 4px 11px; }
  .b-normal { background: #334155; color: #cbd5e1; }
  .home-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 16px; }
  @media (max-width: 540px) { .home-grid { grid-template-columns: 1fr; } }
  .home-card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; display: flex; flex-direction: column; gap: 14px; }
  .home-head { display: flex; align-items: center; gap: 12px; padding-bottom: 12px; border-bottom: 1px solid rgba(51,65,85,0.75); flex-wrap: wrap; }
  .home-icon { width: 38px; height: 38px; object-fit: contain; display: block; }
  .home-title { font-size: 19px; font-weight: bold; color: #f8fafc; letter-spacing: 0.5px; }
  .home-head .b-home { margin-left: auto; }
  .home-pick { font-size: 14px; line-height: 1.65; color: #e2e8f0; background: rgba(15,23,42,0.55); border-left: 3px solid #38bdf8; border-radius: 0 8px 8px 0; padding: 9px 13px; }
  .home-sec-title { font-size: 12px; font-weight: bold; color: #94a3b8; letter-spacing: 0.6px; margin-bottom: 8px; }
  .home-skills { display: flex; flex-direction: column; gap: 10px; }
  .skill-card { background: rgba(15,23,42,0.45); border: 1px solid rgba(51,65,85,0.85); border-radius: 10px; padding: 10px 12px; }
  .skill-card .sk-label { font-size: 13px; font-weight: bold; color: #fde68a; margin-bottom: 7px; }
  .skill-card img { width: 100%; max-width: 420px; height: auto; border-radius: 8px; display: block; }
  .home-kibo-wrap { padding-top: 10px; border-top: 1px dashed rgba(51,65,85,0.85); }
  .chain-flow { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
  .kibo { background: var(--card2); border: 2px solid var(--border); border-radius: 10px; padding: 8px 10px; width: 132px; text-align: center; transition: .15s; position: relative; }
  .kibo:hover { border-color: var(--accent); transform: translateY(-2px); }
  .kibo img { width: 78px; height: 78px; object-fit: contain; display: block; margin: 0 auto 4px; }
  .kibo.kibo-bond { width: 168px; padding: 10px 12px; }
  .kibo.kibo-bond > img { width: 108px; height: 108px; margin: 0 auto 6px; filter: drop-shadow(0 2px 5px rgba(0,0,0,0.4)); }
  .kibo .num { font-size: 11px; color: var(--muted); }
  .kibo .name { font-size: 14px; font-weight: bold; margin: 2px 0; }
  .kibo .elems { display: flex; justify-content: center; gap: 4px; margin-top: 3px; }
  .el { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; padding: 2px 7px 2px 3px; border-radius: 999px; font-weight: bold; background: rgba(15,23,42,0.75); border: 1px solid rgba(255,255,255,0.12); }
  .el img { width: 16px; height: 16px; border-radius: 50%; margin: 0; display: inline-block; }
  .el-火 { color: #ff6b6b; border-color: rgba(255,107,107,0.45); }
  .el-水 { color: #60a5fa; border-color: rgba(96,165,250,0.45); }
  .el-冰 { color: #22d3ee; border-color: rgba(34,211,238,0.45); }
  .el-雷 { color: #818cf8; border-color: rgba(129,140,248,0.45); }
  .el-木 { color: #a3e635; border-color: rgba(163,230,53,0.45); }
  .el-風 { color: #fb923c; border-color: rgba(251,146,60,0.45); }
  .el-地 { color: #d97742; border-color: rgba(217,119,66,0.45); }
  .el-光 { color: #facc15; border-color: rgba(250,204,21,0.45); }
  .el-暗 { color: #c084fc; border-color: rgba(192,132,252,0.45); }
  .el-無 { color: #94a3b8; border-color: rgba(148,163,184,0.45); }
  .arrow { display: flex; flex-direction: column; align-items: center; color: #38bdf8; font-size: 12px; min-width: 70px; text-align: center; }
  .arrow .cond { background: #0f172a; border: 1px solid #334155; padding: 2px 7px; border-radius: 6px; color: #fde68a; font-size: 11px; margin-bottom: 2px; max-width: 140px; }
</style>
</head>
<body>
<div class="wrap">
  <h1>《藍色星原：旅謠》圖鑑與養成攻略</h1>
  <div class="sub">資料來源：BWIKI 奇波成長 + CD喜德 公測全圖鑑整理。</div>

  <div class="main-tabs">
    <button class="main-tab active" data-section="pokedex">📖 奇波圖鑑</button>
    <button class="main-tab" data-section="home">🏡 家園放置推薦</button>
  </div>

  <div class="rare-wrap" id="rareWrap">
    <div class="rare-bar">
      <span class="rare-bar-title">📌 稀有奇波取得方式速查</span>
      <button class="rare-toggle" id="rareToggle">收合速查 ▲</button>
    </div>
    <div class="rare-grid" id="rareGrid">
    <div class="rare-box">
      <h3>💖 角色好感度贈送（野外抓不到）</h3>
      <p>芃芃、米蒂、法蘭塔、米砂、紅寶石、蘭香子、艾妮絲、諾諾、夏兒、末音、莉莉、楓糖（共 12 位角色好感達標解鎖專屬奇波）</p>
    </div>
    <div class="rare-box">
      <h3>🥚 只能孵蛋（恆光之蛋可自選）</h3>
      <p>導電螳、雪球、青華幼狐、鷹嘴獸、寶藍雛龍、熾龍仔（共 6 組進化線）</p>
    </div>
    <div class="rare-box">
      <h3>🛒 需先買道具才會進化</h3>
      <p>霧黏蛙、覆甲犰、穿甲蜥、赤晶甲、咩嗚狼、拉加野豬、灼加野豬、三角蜥、影蝠、幻蝶、雷咚咚</p>
    </div>
    <div class="rare-box">
      <h3>👑 主線／傳說與每週限次</h3>
      <ul class="rare-list">
        <li><b>主線贈送</b>：灰葉苗雞、菜雞、烏爾</li>
        <li><b>傳說奇波</b>：柯瑞夏、阿瑪爾蒂亞<span class="rare-note">└ 每週二選一，共可捕捉 1 隻</span></li>
        <li><b>稀有奇波</b>：星雲伊歐、絨心布里尼<span class="rare-note">└ 每週限抓各 2 隻（每週一、週四刷新）</span></li>
      </ul>
    </div>
  </div>
  </div>

  <div class="controls">
    <input id="search" type="text" placeholder="搜尋奇波名稱、編號或屬性..." />
    <div id="pokedexFilters" style="display:flex;flex-wrap:wrap;gap:8px;">
      <button class="btn active" data-filter="all">全部 (66)</button>
      <button class="btn" data-filter="hatch">🥚 只能孵蛋</button>
      <button class="btn" data-filter="item">🛒 需買道具進化</button>
      <button class="btn" data-filter="story">📖 主線贈送</button>
      <button class="btn" data-filter="bond">💖 好感度6取得</button>
    </div>
    <div class="stats" id="stats"></div>
  </div>

  <div class="chain-list" id="list"></div>
</div>

<script>
const CHAINS = __DATA__;
const EXTRA = __EXTRA__;
const ELEM_ICONS = __ELEM_ICONS__;
const HOME_GUIDE = __HOME_GUIDE__;
const STORAGE_KEY = "azur_promilia_kibo_owned_v1";

const KIBO_BY_NAME = {};
CHAINS.forEach(chain => {
  chain.forEach(it => {
    if (it.type === "kibo" && !KIBO_BY_NAME[it.name]) KIBO_BY_NAME[it.name] = it;
  });
});

function renderElem(e) {
  const ic = ELEM_ICONS[e] ? `<img src="${ELEM_ICONS[e]}" alt="${e}" />` : "";
  return `<span class="el el-${e}">${ic}${e}</span>`;
}
let owned = new Set(JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]"));
let section = "pokedex";
let filter = "all";

function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify([...owned]));
}

function render() {
  const q = document.getElementById("search").value.trim().toLowerCase();
  const list = document.getElementById("list");
  list.innerHTML = "";
  let totalKibos = 0, ownedKibos = 0;

  if (section === "home") {
    const grid = document.createElement("div");
    grid.className = "home-grid";
    let shown = 0;
    HOME_GUIDE.forEach(h => {
      const hay = (h.cat + " " + h.count + " " + h.pick + " " + h.skills.map(s => s.name + " " + s.desc).join(" ") + " " + h.kibos.join(" ")).toLowerCase();
      if (q && !hay.includes(q)) return;
      shown++;
      const card = document.createElement("div");
      card.className = "home-card";
      const skillsHtml = h.skills.map(s => `
        <div class="skill-card">
          <div class="sk-label">✨ ${s.name}</div>
          <img src="${s.img}" alt="${s.name}" />
        </div>
      `).join("");

      let kibosHtml = "";
      if (h.kibos && h.kibos.length > 0) {
        const kCards = h.kibos.map(name => {
          const k = KIBO_BY_NAME[name];
          if (!k) return "";
          const key = k.num + "_" + k.name;
          return `
            <div class="kibo" style="cursor:default;">
              <img src="${k.img}" alt="${k.name}" loading="lazy" referrerpolicy="no-referrer" />
              <div class="num">${k.num} · ${k.stage}</div>
              <div class="name">${k.name}</div>
              <div class="elems">${k.elem.map(renderElem).join("")}</div>
            </div>
          `;
        }).join("");
        kibosHtml = `<div class="home-kibo-wrap"><div class="home-sec-title">⭐ 推薦奇波</div><div class="chain-flow">${kCards}</div></div>`;
      }

      card.innerHTML = `
        <div class="home-head">
          <img class="home-icon" src="${h.icon}" alt="${h.cat}" />
          <span class="home-title">${h.cat}</span>
          <span class="badge b-home">${h.count}</span>
        </div>
        <div class="home-pick">${h.pick}</div>
        <div>
          <div class="home-sec-title">🎯 所需技能</div>
          <div class="home-skills">${skillsHtml}</div>
        </div>
        ${kibosHtml}
      `;
      grid.appendChild(card);
    });
    list.appendChild(grid);
    document.getElementById("stats").textContent = `家園放置推薦：共 ${shown} / ${HOME_GUIDE.length} 種工作類別（總計建議放置 20 隻）`;
    return;
  }

  if (filter === "bond") {
    EXTRA.bond.forEach(b => {
      const hay = (b.char + " " + b.num + " " + b.name + " " + b.elem.join(" ")).toLowerCase();
      if (q && !hay.includes(q)) return;
      const key = b.num + "_" + b.name;
      const card = document.createElement("div");
      card.className = "chain-card";
      card.innerHTML = `
        <div class="chain-head"><span class="badge b-bond">💖 ${b.char} 好感度 6 取得（野外抓不到）</span></div>
        <div class="chain-flow">
          <div class="kibo kibo-bond">
            ${b.img ? `<img src="${b.img}" alt="${b.name}" />` : `<div style="height:108px;display:flex;align-items:center;justify-content:center;color:#64748b;font-size:12px;">待補圖</div>`}
            <div class="num">${b.num} · ${b.note}</div>
            <div class="name">${b.name}</div>
            <div class="elems">${b.elem.map(renderElem).join("")}</div>
          </div>
        </div>
      `;
      list.appendChild(card);
    });
    document.getElementById("stats").textContent = `好感度6專屬奇波：共 ${EXTRA.bond.length} 位角色`;
    return;
  }

  if (filter === "hatch") {
    EXTRA.egg.forEach(eg => {
      const hay = (eg.num + " " + eg.name + " " + eg.elem.join(" ") + " " + eg.note).toLowerCase();
      if (q && !hay.includes(q)) return;
      const key = eg.num + "_" + eg.name;
      const card = document.createElement("div");
      card.className = "chain-card";
      card.innerHTML = `
        <div class="chain-head"><span class="badge b-hatch">🥚 只能孵蛋（${eg.note}）</span></div>
        <div class="chain-flow">
          <div class="kibo" style="width:168px;">
            <img src="${eg.img}" alt="${eg.name}" />
            <div class="num">${eg.num}</div>
            <div class="name">${eg.name}</div>
            <div class="elems">${eg.elem.map(renderElem).join("")}</div>
          </div>
        </div>
      `;
      list.appendChild(card);
    });
  }

  if (filter === "story" && EXTRA.story) {
    EXTRA.story.forEach(st => {
      const hay = (st.num + " " + st.name + " " + st.elem.join(" ") + " " + st.note).toLowerCase();
      if (q && !hay.includes(q)) return;
      const key = st.num + "_" + st.name;
      const card = document.createElement("div");
      card.className = "chain-card";
      card.innerHTML = `
        <div class="chain-head"><span class="badge b-story">📖 主線贈送（${st.note}）</span></div>
        <div class="chain-flow">
          <div class="kibo" style="width:168px;">
            <img src="${st.img}" alt="${st.name}" />
            <div class="num">${st.num}</div>
            <div class="name">${st.name}</div>
            <div class="elems">${st.elem.map(renderElem).join("")}</div>
          </div>
        </div>
      `;
      list.appendChild(card);
    });
  }

  CHAINS.forEach(chain => {
    const meta = chain[chain.length - 1];
    const items = chain.slice(0, -1);
    const kibos = items.filter(x => x.type === "kibo");
    kibos.forEach(k => { totalKibos++; if (owned.has(k.num + "_" + k.name)) ownedKibos++; });

    if (filter === "hatch" && !meta.tags.includes("hatch")) return;
    if (filter === "item" && !meta.tags.includes("item")) return;
    if (filter === "story" && !meta.tags.includes("story")) return;
    if (filter === "unowned" && kibos.every(k => owned.has(k.num + "_" + k.name))) return;

    if (q) {
      const hay = kibos.map(k => k.num + " " + k.name + " " + k.elem.join(" ")).join(" ").toLowerCase();
      if (!hay.includes(q)) return;
    }

    const card = document.createElement("div");
    card.className = "chain-card";

    if (meta.tags.length > 0) {
      const head = document.createElement("div");
      head.className = "chain-head";
      if (meta.tags.includes("starter")) head.innerHTML += '<span class="badge b-starter">⭐ 御三家（初始三選一／孵蛋）</span>';
      if (meta.tags.includes("hatch")) head.innerHTML += '<span class="badge b-hatch">🥚 只能孵蛋（恆光之蛋可自選）</span>';
      if (meta.tags.includes("item")) head.innerHTML += '<span class="badge b-item">🛒 需先買道具進化</span>';
      if (meta.tags.includes("story")) head.innerHTML += '<span class="badge b-story">📖 主線贈送</span>';
      card.appendChild(head);
    }

    const flow = document.createElement("div");
    flow.className = "chain-flow";
    items.forEach(it => {
      if (it.type === "kibo") {
        const div = document.createElement("div");
        div.className = "kibo";
        div.innerHTML = `
          <img src="${it.img}" alt="${it.name}" loading="lazy" referrerpolicy="no-referrer" />
          <div class="num">${it.num} · ${it.stage}</div>
          <div class="name">${it.name}</div>
          <div class="elems">${it.elem.map(renderElem).join("")}</div>
        `;
        flow.appendChild(div);
      } else {
        const arr = document.createElement("div");
        arr.className = "arrow";
        arr.innerHTML = `<div>━━▶</div>`;
        flow.appendChild(arr);
      }
    });
    card.appendChild(flow);
    list.appendChild(card);
  });

  document.getElementById("stats").textContent = `共 ${totalKibos} 隻奇波`;
}

document.querySelectorAll(".main-tab").forEach(t => {
  t.onclick = () => {
    document.querySelectorAll(".main-tab").forEach(x => x.classList.remove("active"));
    t.classList.add("active");
    section = t.dataset.section;
    const isPokedex = section === "pokedex";
    document.getElementById("rareWrap").classList.toggle("hidden", !isPokedex);
    document.getElementById("pokedexFilters").classList.toggle("hidden", !isPokedex);
    document.getElementById("search").placeholder = isPokedex ? "搜尋奇波名稱、編號或屬性..." : "搜尋家園類別、技能或推薦奇波...";
    document.getElementById("search").value = "";
    render();
  };
});

document.getElementById("rareToggle").onclick = () => {
  const grid = document.getElementById("rareGrid");
  const collapsed = grid.classList.toggle("hidden");
  document.getElementById("rareToggle").textContent = collapsed ? "展開速查 ▼" : "收合速查 ▲";
};

document.querySelectorAll(".btn").forEach(b => {
  b.onclick = () => {
    document.querySelectorAll(".btn").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    filter = b.dataset.filter;
    render();
  };
});
document.getElementById("search").oninput = render;
render();
</script>
</body>
</html>
"""

with open(os.path.join(out_dir, "data", "extra_kibos.json"), "r", encoding="utf-8") as f:
    extra_data = json.load(f)

with open(os.path.join(out_dir, "data", "elem_icons.json"), "r", encoding="utf-8") as f:
    elem_icons = json.load(f)

with open(os.path.join(out_dir, "data", "home_guide.json"), "r", encoding="utf-8") as f:
    home_guide = json.load(f)

html_final = (
    html_template
    .replace("__DATA__", json.dumps(chains, ensure_ascii=False))
    .replace("__EXTRA__", json.dumps(extra_data, ensure_ascii=False))
    .replace("__ELEM_ICONS__", json.dumps(elem_icons, ensure_ascii=False))
    .replace("__HOME_GUIDE__", json.dumps(home_guide, ensure_ascii=False))
)
with open(out_html, "w", encoding="utf-8") as f:
    f.write(html_final)
print("Generated HTML:", out_html, "Chains:", len(chains))
