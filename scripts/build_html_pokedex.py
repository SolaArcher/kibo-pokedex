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
<title>《藍色星原：旅謠》奇波進化史與稀有奇波圖鑑</title>
<style>
  :root {
    --bg: #0f172a; --card: #1e293b; --card2: #273449; --border: #334155;
    --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8; --gold: #f59e0b;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Microsoft JhengHei", "PingFang TC", sans-serif; background: var(--bg); color: var(--text); padding: 20px; }
  .wrap { max-width: 1280px; margin: 0 auto; }
  h1 { margin: 0 0 6px; font-size: 26px; background: linear-gradient(90deg, #38bdf8, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .sub { color: var(--muted); font-size: 13px; margin-bottom: 18px; }
  .rare-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; margin-bottom: 22px; }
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
  .b-normal { background: #334155; color: #cbd5e1; }
  .chain-flow { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
  .kibo { background: var(--card2); border: 2px solid var(--border); border-radius: 10px; padding: 8px 10px; width: 132px; text-align: center; cursor: pointer; transition: .15s; position: relative; }
  .kibo:hover { border-color: var(--accent); transform: translateY(-2px); }
  .kibo.owned { border-color: #22c55e; background: #14332a; }
  .kibo.owned::after { content: "✓"; position: absolute; top: 5px; right: 7px; background: #22c55e; color: #052e16; font-weight: bold; font-size: 11px; width: 18px; height: 18px; line-height: 18px; border-radius: 50%; }
  .kibo img { width: 78px; height: 78px; object-fit: contain; display: block; margin: 0 auto 4px; }
  .kibo.kibo-bond { width: 210px; padding: 12px 14px; }
  .kibo.kibo-bond img { width: 148px; height: 148px; margin: 0 auto 8px; image-rendering: -webkit-optimize-contrast; filter: drop-shadow(0 2px 6px rgba(0,0,0,0.45)); }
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
  <h1>《藍色星原：旅謠》奇波進化史與稀有奇波圖鑑</h1>
  <div class="sub">點擊任意奇波卡片可打勾記錄收集進度（自動儲存在瀏覽器）。資料來源：BWIKI 奇波成長 + CD喜德 公測全圖鑑整理。</div>

  <div class="rare-grid">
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
        <li><b>傳說奇波</b>：柯瑞夏（NO.196）、阿瑪爾蒂亞（NO.197）<span class="rare-note">└ 每週二選一，共可捕捉 1 隻</span></li>
        <li><b>稀有奇波</b>：星雲伊歐、絨心布里尼<span class="rare-note">└ 每週限抓各 2 隻（每週一、週四刷新）</span></li>
      </ul>
    </div>
  </div>

  <div class="controls">
    <input id="search" type="text" placeholder="搜尋奇波名稱、編號或屬性..." />
    <button class="btn active" data-filter="all">全部 (66)</button>
    <button class="btn" data-filter="hatch">🥚 只能孵蛋</button>
    <button class="btn" data-filter="item">🛒 需買道具進化</button>
    <button class="btn" data-filter="story">📖 主線贈送</button>
    <button class="btn" data-filter="bond">💖 好感度6取得</button>
    <div class="stats" id="stats"></div>
  </div>

  <div class="chain-list" id="list"></div>
</div>

<script>
const CHAINS = __DATA__;
const EXTRA = __EXTRA__;
const ELEM_ICONS = __ELEM_ICONS__;
const STORAGE_KEY = "azur_promilia_kibo_owned_v1";

function renderElem(e) {
  const ic = ELEM_ICONS[e] ? `<img src="${ELEM_ICONS[e]}" alt="${e}" />` : "";
  return `<span class="el el-${e}">${ic}${e}</span>`;
}
let owned = new Set(JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]"));
let filter = "all";

function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify([...owned]));
}

function render() {
  const q = document.getElementById("search").value.trim().toLowerCase();
  const list = document.getElementById("list");
  list.innerHTML = "";
  let totalKibos = 0, ownedKibos = 0;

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
          <div class="kibo kibo-bond${owned.has(key) ? " owned" : ""}">
            ${b.img ? `<img src="${b.img}" alt="${b.name}" />` : `<div style="height:148px;display:flex;align-items:center;justify-content:center;color:#64748b;font-size:12px;">待補圖</div>`}
            <div class="num">${b.num} · ${b.note}</div>
            <div class="name">${b.name}</div>
            <div class="elems">${b.elem.map(renderElem).join("")}</div>
          </div>
        </div>
      `;
      card.querySelector(".kibo").onclick = () => {
        if (owned.has(key)) owned.delete(key); else owned.add(key);
        save(); render();
      };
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
          <div class="kibo${owned.has(key) ? " owned" : ""}" style="width:168px;">
            <img src="${eg.img}" alt="${eg.name}" />
            <div class="num">${eg.num}</div>
            <div class="name">${eg.name}</div>
            <div class="elems">${eg.elem.map(renderElem).join("")}</div>
          </div>
        </div>
      `;
      card.querySelector(".kibo").onclick = () => {
        if (owned.has(key)) owned.delete(key); else owned.add(key);
        save(); render();
      };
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
          <div class="kibo${owned.has(key) ? " owned" : ""}" style="width:168px;">
            <img src="${st.img}" alt="${st.name}" />
            <div class="num">${st.num}</div>
            <div class="name">${st.name}</div>
            <div class="elems">${st.elem.map(renderElem).join("")}</div>
          </div>
        </div>
      `;
      card.querySelector(".kibo").onclick = () => {
        if (owned.has(key)) owned.delete(key); else owned.add(key);
        save(); render();
      };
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
        const key = it.num + "_" + it.name;
        const div = document.createElement("div");
        div.className = "kibo" + (owned.has(key) ? " owned" : "");
        div.innerHTML = `
          <img src="${it.img}" alt="${it.name}" loading="lazy" referrerpolicy="no-referrer" />
          <div class="num">${it.num} · ${it.stage}</div>
          <div class="name">${it.name}</div>
          <div class="elems">${it.elem.map(renderElem).join("")}</div>
        `;
        div.onclick = () => {
          if (owned.has(key)) owned.delete(key); else owned.add(key);
          save();
          render();
        };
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

  document.getElementById("stats").textContent = `已收集：${ownedKibos} / ${totalKibos}`;
}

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

html_final = html_template.replace("__DATA__", json.dumps(chains, ensure_ascii=False)).replace("__EXTRA__", json.dumps(extra_data, ensure_ascii=False)).replace("__ELEM_ICONS__", json.dumps(elem_icons, ensure_ascii=False))
with open(out_html, "w", encoding="utf-8") as f:
    f.write(html_final)
print("Generated HTML:", out_html, "Chains:", len(chains))
