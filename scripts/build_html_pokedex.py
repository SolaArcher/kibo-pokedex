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
            st_fixed = fix_tc(stage.strip()).replace("完全体", "超限體").replace("完全體", "超限體")
            if num.strip().upper() == "NO.161":
                st_fixed = "成長期"
            chain.append({
                "type": "kibo",
                "num": num.strip(),
                "name": fix_tc(name.strip()),
                "elem": elem,
                "stage": st_fixed,
                "img": img.strip(),
            })
        elif need_html:
            need_txt = re.sub(r"<[^>]+>", " ", need_html)
            need_txt = re.sub(r"Lv\.\s*\d+", "", need_txt)
            need_txt = fix_tc(re.sub(r"\s+", " ", need_txt).strip(" 、,"))
            chain.append({"type": "need", "cond": need_txt})
    if chain and not any(x.get("type") == "kibo" and x.get("num") in ("NO.0", "NO.000", "") for x in chain):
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

# Merge official 3217420 icons & 18 missing kibos, then sort all chains by NO.xxx
patch_path = os.path.join(r"C:\Users\Sola\.gemini\antigravity\scratch\kibo_pokedex", "data", "official_kibo_patch.json")
if os.path.exists(patch_path):
    with open(patch_path, "r", encoding="utf-8") as f:
        patch = json.load(f)
    off_imgs = patch.get("official_imgs", {})
    for c in chains:
        for it in c:
            if it.get("type") == "kibo":
                n_up = it["num"].upper()
                if n_up in off_imgs:
                    it["img"] = off_imgs[n_up]
                # Normalize NO.1 -> NO.001 for clean display
                m_num = re.match(r"^NO\.(\d+)([A-Z]*)$", n_up)
                if m_num:
                    it["num"] = f"NO.{int(m_num.group(1)):03d}{m_num.group(2)}"
    chains.extend(patch.get("extra_chains", []))

def chain_sort_key(c):
    for it in c:
        if it.get("type") == "kibo":
            m = re.match(r"^NO\.(\d+)", it["num"].upper())
            if m:
                return int(m.group(1))
    return 9999

chains.sort(key=chain_sort_key)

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
  .b-legend { background: linear-gradient(90deg, #b45309, #d97706); color: #fef3c7; }
  .b-weekly { background: #6d28d9; color: #ede9fe; }
  .b-home { background: linear-gradient(135deg, rgba(14,116,144,0.45), rgba(37,99,235,0.35)); border: 1.5px solid #38bdf8; color: #f0f9ff; font-size: 14.5px; padding: 5px 14px; box-shadow: 0 0 10px rgba(56,189,248,0.22); letter-spacing: 0.3px; }
  .b-home .cnt-num { font-size: 18px; color: #fde047; font-weight: 900; margin: 0 2px; }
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
  .elem-page { display: flex; flex-direction: column; gap: 18px; }
  .elem-top-grid { display: grid; grid-template-columns: minmax(320px, 1.15fr) minmax(280px, 0.85fr); gap: 16px; }
  @media (max-width: 820px) { .elem-top-grid { grid-template-columns: 1fr; } }
  .elem-panel { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; }
  .elem-panel h2 { margin: 0 0 6px; font-size: 17px; color: #f8fafc; }
  .elem-panel .ep-sub { font-size: 12px; color: var(--muted); margin-bottom: 14px; }
  .elem-svg-wrap { display: flex; flex-direction: column; align-items: center; gap: 12px; }
  .elem-svg { width: 100%; max-width: 420px; height: auto; user-select: none; }
  .elem-node { cursor: pointer; transition: opacity .15s; }
  .elem-node:hover circle { stroke-width: 3.5; }
  .elem-extras { display: flex; align-items: center; justify-content: center; gap: 18px; flex-wrap: wrap; padding-top: 8px; border-top: 1px dashed rgba(51,65,85,0.8); width: 100%; }
  .elem-pill-btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px; border: 2px solid var(--border); background: var(--card2); color: var(--text); font-size: 13px; font-weight: bold; cursor: pointer; transition: .15s; }
  .elem-pill-btn:hover { border-color: var(--accent); }
  .elem-pill-btn.active { border-color: #38bdf8; background: #0c4a6e; box-shadow: 0 0 10px rgba(56,189,248,0.35); }
  .elem-pill-btn img { width: 20px; height: 20px; border-radius: 50%; }
  .elem-legend { display: flex; gap: 16px; font-size: 12px; color: #cbd5e1; justify-content: center; }
  .elem-detail-head { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; padding-bottom: 12px; border-bottom: 1px solid rgba(51,65,85,0.75); }
  .elem-detail-head img { width: 42px; height: 42px; border-radius: 50%; }
  .elem-detail-head .ed-name { font-size: 20px; font-weight: bold; }
  .elem-detail-row { background: rgba(15,23,42,0.55); border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; border-left: 3px solid transparent; }
  .elem-detail-row.strong { border-left-color: #22c55e; }
  .elem-detail-row.weak { border-left-color: #ef4444; }
  .elem-detail-row.neutral { border-left-color: #94a3b8; }
  .elem-detail-row .ed-lbl { font-size: 14px; font-weight: bold; margin-bottom: 10px; color: #cbd5e1; }
  .elem-detail-row.strong .ed-lbl { color: #4ade80; }
  .elem-detail-row.weak .ed-lbl { color: #f87171; }
  .elem-detail-row .el { font-size: 14px; padding: 4px 10px 4px 5px; gap: 5px; }
  .elem-detail-row .el img { width: 20px; height: 20px; }
  .elem-detail-note { font-size: 14.5px; line-height: 1.8; color: #f1f5f9; }
  .elem-chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .calc-btns { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
  .calc-res { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
  .elem-table { width: 100%; border-collapse: collapse; font-size: 13px; }
  .elem-table th { text-align: left; padding: 9px 10px; color: #94a3b8; border-bottom: 1px solid var(--border); font-size: 12px; }
  .elem-table td { padding: 9px 10px; border-bottom: 1px solid rgba(51,65,85,0.5); vertical-align: middle; }
  .elem-table tr { cursor: pointer; transition: background .12s; }
  .elem-table tbody tr:hover { background: rgba(56,189,248,0.08); }
  .elem-table tbody tr.active-row { background: rgba(2,132,199,0.22); }
  .eq-toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 16px; }
  .eq-set-card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; margin-bottom: 16px; }
  .eq-set-head { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; padding-bottom: 10px; border-bottom: 1px solid rgba(51,65,85,0.75); }
  .eq-set-title { font-size: 18px; font-weight: bold; color: #f8fafc; }
  .eq-bonus-list { display: flex; flex-direction: column; gap: 8px; margin-bottom: 14px; }
  .eq-bonus { background: rgba(15,23,42,0.58); border-left: 3px solid #38bdf8; border-radius: 0 8px 8px 0; padding: 8px 12px; font-size: 13.5px; line-height: 1.65; color: #e2e8f0; }
  .eq-bonus b.eq-cnt { color: #fde047; margin-right: 6px; }
  .eq-grid { display: flex; flex-wrap: wrap; gap: 10px; }
  .eq-item { background: var(--card2); border: 2px solid var(--border); border-radius: 12px; padding: 10px; width: 136px; text-align: center; cursor: pointer; transition: .15s; position: relative; }
  .eq-item:hover { transform: translateY(-2px); box-shadow: 0 6px 16px rgba(0,0,0,0.35); }
  .eq-r-金 { border-color: rgba(245,158,11,0.75); background: linear-gradient(180deg, rgba(120,53,15,0.28), var(--card2)); }
  .eq-r-紫 { border-color: rgba(168,85,247,0.75); background: linear-gradient(180deg, rgba(88,28,135,0.28), var(--card2)); }
  .eq-r-藍 { border-color: rgba(59,130,246,0.7); background: linear-gradient(180deg, rgba(30,58,138,0.28), var(--card2)); }
  .eq-r-綠 { border-color: rgba(34,197,94,0.65); background: linear-gradient(180deg, rgba(20,83,45,0.25), var(--card2)); }
  .eq-r-白 { border-color: rgba(148,163,184,0.5); }
  .eq-item img { width: 76px; height: 76px; object-fit: contain; display: block; margin: 0 auto 6px; }
  .eq-item .eq-name { font-size: 13.5px; font-weight: bold; color: #f8fafc; margin-bottom: 4px; }
  .eq-item .eq-meta { font-size: 11px; color: #94a3b8; display: flex; justify-content: center; gap: 4px; flex-wrap: wrap; }
  .eq-pill { font-size: 10.5px; padding: 1px 6px; border-radius: 999px; font-weight: bold; }
  .eq-p-金 { background: rgba(245,158,11,0.2); color: #fcd34d; border: 1px solid rgba(245,158,11,0.5); }
  .eq-p-紫 { background: rgba(168,85,247,0.2); color: #d8b4fe; border: 1px solid rgba(168,85,247,0.5); }
  .eq-p-藍 { background: rgba(59,130,246,0.2); color: #93c5fd; border: 1px solid rgba(59,130,246,0.5); }
  .eq-p-綠 { background: rgba(34,197,94,0.2); color: #86efac; border: 1px solid rgba(34,197,94,0.5); }
  .eq-p-白 { background: rgba(148,163,184,0.2); color: #e2e8f0; border: 1px solid rgba(148,163,184,0.45); }
  .eq-elem-dot { position: absolute; top: 6px; right: 6px; font-size: 10px; padding: 1px 5px; border-radius: 999px; background: rgba(56,189,248,0.2); color: #7dd3fc; border: 1px solid rgba(56,189,248,0.45); }
  .eq-item img.eq-elem-icon { position: absolute; top: 7px; left: 7px; width: 20px; height: 20px; margin: 0; border-radius: 50%; box-shadow: 0 1px 4px rgba(0,0,0,0.45); }
  .eq-entry-card { background: rgba(15,23,42,0.58); border: 1px solid #334155; border-radius: 10px; padding: 11px 13px; margin-top: 8px; }
  .eq-entry-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 5px; flex-wrap: wrap; }
  .eq-entry-name { font-size: 14.5px; font-weight: bold; color: #7dd3fc; }
  .eq-entry-route { font-size: 11.5px; color: #94a3b8; margin-top: 5px; }
  .eq-entry-details { margin-top: 10px; }
  .eq-entry-details summary {
    list-style: none;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 7px 12px;
    border-radius: 9px;
    background: rgba(56,189,248,0.10);
    border: 1px solid rgba(56,189,248,0.35);
    color: #7dd3fc;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    user-select: none;
    transition: all .15s;
  }
  .eq-entry-details summary::-webkit-details-marker { display: none; }
  .eq-entry-details summary:hover {
    background: rgba(56,189,248,0.18);
    border-color: rgba(125,211,252,0.7);
    color: #e0f2fe;
  }
  .eq-entry-details[open] summary {
    background: rgba(56,189,248,0.16);
    border-color: rgba(56,189,248,0.55);
    border-bottom-left-radius: 0;
    border-bottom-right-radius: 0;
  }
  .eq-entry-details .eq-det-arrow {
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(15,23,42,0.55);
    color: #bae6fd;
    white-space: nowrap;
  }
  .eq-entry-details .eq-det-arrow::after { content: "點擊展開 ▼"; }
  .eq-entry-details[open] .eq-det-arrow::after { content: "收合 ▲"; }
  .eq-entry-details[open] .eq-lv-table {
    margin-top: 0;
    border: 1px solid rgba(56,189,248,0.28);
    border-top: none;
    border-bottom-left-radius: 9px;
    border-bottom-right-radius: 9px;
    overflow: hidden;
  }
  .eq-qual-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 10px 0 12px; padding: 8px 12px; background: rgba(15,23,42,0.55); border: 1px solid rgba(148,163,184,0.16); border-radius: 12px; }
  .eq-qual-btns { display: flex; gap: 6px; flex-wrap: wrap; }
  .eq-qual-btn { padding: 4px 10px; border-radius: 999px; border: 1px solid rgba(148,163,184,0.28); background: rgba(30,41,59,0.7); color: #cbd5e1; font-size: 12px; font-weight: 600; cursor: pointer; transition: all .15s; }
  .eq-qual-btn:hover { border-color: #94a3b8; color: #fff; }
  .eq-qual-btn.q1.active { background: #475569; border-color: #cbd5e1; color: #fff; }
  .eq-qual-btn.q2.active { background: #15803d; border-color: #4ade80; color: #fff; }
  .eq-qual-btn.q3.active { background: #1d4ed8; border-color: #60a5fa; color: #fff; }
  .eq-qual-btn.q4.active { background: #7e22ce; border-color: #c084fc; color: #fff; }
  .eq-qual-btn.q5.active { background: linear-gradient(135deg, #d97706, #eab308); border-color: #fef08a; color: #0f172a; }
  .eq-qual-note { margin-top: 8px; font-size: 11.5px; color: #94a3b8; }
  .eq-qual-guide { background: rgba(15,23,42,0.68); border: 1px solid rgba(250,204,21,0.28); border-radius: 14px; padding: 14px 16px; margin-bottom: 16px; }
  .eq-qual-guide-title { font-size: 15px; font-weight: 700; color: #fde047; margin-bottom: 6px; display: flex; align-items: center; gap: 6px; }
  .eq-qual-guide-desc { font-size: 12.5px; color: #cbd5e1; margin-bottom: 10px; line-height: 1.55; }
  .eq-qual-tbl { width: 100%; border-collapse: collapse; font-size: 13px; }
  .eq-qual-tbl th, .eq-qual-tbl td { padding: 7px 10px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: left; }
  .eq-qual-tbl th { color: #94a3b8; font-weight: 600; font-size: 12px; background: rgba(30,41,59,0.55); }
  .eq-qual-tbl tr:last-child td { border-bottom: none; }
  .eq-qbadge { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; }
  .eq-qbadge.q1 { background: rgba(100,116,139,0.35); color: #e2e8f0; border: 1px solid rgba(148,163,184,0.45); }
  .eq-qbadge.q2 { background: rgba(21,128,61,0.35); color: #86efac; border: 1px solid rgba(74,222,128,0.45); }
  .eq-qbadge.q3 { background: rgba(29,78,216,0.35); color: #93c5fd; border: 1px solid rgba(96,165,250,0.45); }
  .eq-qbadge.q4 { background: rgba(126,34,206,0.35); color: #d8b4fe; border: 1px solid rgba(192,132,252,0.45); }
  .eq-qbadge.q5 { background: linear-gradient(135deg, rgba(217,119,6,0.85), rgba(234,179,8,0.85)); color: #0f172a; border: 1px solid #fef08a; }
  .eq-lv-table { width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 12.5px; }
  .eq-lv-table td { padding: 4px 8px; border-bottom: 1px solid rgba(51,65,85,0.45); }
  .eq-lv-table td:first-child { width: 52px; color: #38bdf8; font-weight: bold; }
  .eq-lv-table tr.cur-lv { background: rgba(56,189,248,0.14); }
  .chain-flow { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
  .kibo { background: var(--card2); border: 2px solid var(--border); border-radius: 10px; padding: 8px 10px; width: 132px; text-align: center; cursor: pointer; transition: .15s; position: relative; }
  .kibo:hover { border-color: var(--accent); transform: translateY(-2px); }
  .modal-mask { position: fixed; inset: 0; background: rgba(2,6,23,0.75); backdrop-filter: blur(4px); display: flex; align-items: center; justify-content: center; z-index: 100; padding: 16px; }
  .modal-box { background: #1e293b; border: 1px solid #475569; border-radius: 16px; width: 100%; max-width: 580px; max-height: 86vh; overflow-y: auto; padding: 20px 22px; box-shadow: 0 20px 50px rgba(0,0,0,0.6); position: relative; }
  .modal-close { position: absolute; top: 14px; right: 14px; width: 32px; height: 32px; border-radius: 50%; border: 1px solid #475569; background: #0f172a; color: #cbd5e1; font-size: 18px; cursor: pointer; display: flex; align-items: center; justify-content: center; }
  .modal-close:hover { border-color: var(--accent); color: #fff; }
  .modal-head { display: flex; align-items: center; gap: 16px; padding-bottom: 14px; border-bottom: 1px solid rgba(71,85,105,0.7); margin-bottom: 16px; }
  .modal-head > img { width: 84px; height: 84px; object-fit: contain; flex-shrink: 0; filter: drop-shadow(0 2px 6px rgba(0,0,0,0.45)); }
  .modal-title { font-size: 20px; font-weight: bold; color: #f8fafc; margin-bottom: 6px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .modal-num { font-size: 12px; color: #94a3b8; font-weight: normal; }
  .modal-tags { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .m-tag { font-size: 12px; padding: 2px 9px; border-radius: 999px; background: rgba(15,23,42,0.75); border: 1px solid rgba(148,163,184,0.28); color: #cbd5e1; }
  .lv-bar { display: flex; align-items: center; justify-content: space-between; gap: 14px; background: linear-gradient(135deg, rgba(15,23,42,0.85), rgba(30,41,59,0.65)); border: 1px solid rgba(56,189,248,0.22); border-radius: 14px; padding: 11px 16px; margin-bottom: 16px; flex-wrap: wrap; }
  .lv-bar-lbl { font-size: 13px; font-weight: bold; color: #cbd5e1; letter-spacing: 0.5px; display: flex; align-items: center; gap: 6px; }
  .lv-track-wrap { position: relative; display: flex; align-items: center; justify-content: space-between; flex: 1; min-width: 230px; max-width: 340px; padding: 0 2px; }
  .lv-track-bg { position: absolute; left: 16px; right: 16px; top: 50%; height: 3px; background: #334155; transform: translateY(-50%); border-radius: 999px; z-index: 0; }
  .lv-track-fill { position: absolute; left: 16px; top: 50%; height: 3px; background: linear-gradient(90deg, #38bdf8, #818cf8); transform: translateY(-50%); border-radius: 999px; z-index: 1; transition: width .22s ease; box-shadow: 0 0 8px rgba(56,189,248,0.55); }
  .lv-btn { position: relative; z-index: 2; padding: 5px 11px; border-radius: 999px; border: 1.5px solid #475569; background: #0f172a; color: #94a3b8; font-size: 12px; font-weight: bold; cursor: pointer; transition: all .18s ease; }
  .lv-btn:hover { border-color: #38bdf8; color: #f8fafc; transform: translateY(-1px); }
  .lv-btn.passed { border-color: rgba(56,189,248,0.55); color: #bae6fd; background: #132238; }
  .lv-btn.active { border-color: #7dd3fc; background: linear-gradient(135deg, #0284c7, #6366f1); color: #fff; transform: scale(1.08); box-shadow: 0 0 12px rgba(56,189,248,0.6); }
  .hl-num { color: #38bdf8; font-weight: bold; }
  .m-skill-list { display: flex; flex-direction: column; gap: 12px; }
  .m-skill { background: rgba(15,23,42,0.62); border: 1px solid #334155; border-radius: 12px; padding: 13px 15px; }
  .m-skill-name { font-size: 15px; font-weight: bold; color: #f8fafc; margin-bottom: 6px; display: flex; align-items: center; gap: 8px; }
  .m-skill-badge { font-size: 11px; padding: 2px 7px; border-radius: 999px; background: rgba(250,204,21,0.16); color: #fde047; border: 1px solid rgba(250,204,21,0.4); }
  .m-skill-debuff { font-size: 11px; padding: 2px 7px; border-radius: 999px; background: rgba(244,63,94,0.16); color: #fda4af; border: 1px solid rgba(244,63,94,0.42); }
  .m-skill-desc { font-size: 14px; line-height: 1.75; color: #e2e8f0; }
  .hl-team { background: rgba(250,204,21,0.18); color: #fef08a; padding: 1px 5px; border-radius: 4px; font-weight: bold; border-bottom: 1px solid rgba(250,204,21,0.55); }
  .hl-debuff { background: rgba(244,63,94,0.16); color: #fecdd3; padding: 1px 5px; border-radius: 4px; font-weight: bold; border-bottom: 1px solid rgba(244,63,94,0.55); }
  .hl-火 { color: #ff6b6b; font-weight: bold; }
  .hl-水 { color: #60a5fa; font-weight: bold; }
  .hl-冰 { color: #22d3ee; font-weight: bold; }
  .hl-雷 { color: #818cf8; font-weight: bold; }
  .hl-木 { color: #a3e635; font-weight: bold; }
  .hl-風 { color: #fb923c; font-weight: bold; }
  .hl-地 { color: #d97742; font-weight: bold; }
  .hl-光 { color: #facc15; font-weight: bold; }
  .hl-暗 { color: #c084fc; font-weight: bold; }
  .hl-無 { color: #cbd5e1; font-weight: bold; }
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
    <button class="main-tab" data-section="elem">⚡ 屬性相剋</button>
    <button class="main-tab" data-section="equip">⚔️ 裝備圖鑑</button>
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

  <div class="controls" id="controlsBar">
    <input id="search" type="text" placeholder="搜尋奇波名稱、編號或屬性..." />
    <div id="pokedexFilters" style="display:flex;flex-wrap:wrap;gap:8px;">
      <button class="btn active" data-filter="all">全部 (81)</button>
      <button class="btn" data-filter="hatch">🥚 只能孵蛋</button>
      <button class="btn" data-filter="bond">💖 好感度6取得</button>
      <button class="btn" data-filter="story">📖 主線贈送</button>
      <button class="btn" data-filter="item">🛒 需買道具進化</button>
    </div>
    <div class="stats" id="stats"></div>
  </div>

  <div class="chain-list" id="list"></div>
</div>

<div class="modal-mask hidden" id="kiboModal">
  <div class="modal-box" id="kiboModalBox"></div>
</div>

<script>
const CHAINS = __DATA__;
const EXTRA = __EXTRA__;
const ELEM_ICONS = __ELEM_ICONS__;
const HOME_GUIDE = __HOME_GUIDE__;
const KIBO_SKILLS = __KIBO_SKILLS__;
const EQUIPMENT = __EQUIPMENT__;
const STORAGE_KEY = "azur_promilia_kibo_owned_v1";
let eqRarityFilter = "all";
let eqEnhLv = 15;
let eqStarLv = 6;
let eqQuality = 5;
const EQ_QUALITIES = [
  { id: 1, name: "新手", mult: 1.6 },
  { id: 2, name: "進階", mult: 1.7 },
  { id: 3, name: "精良", mult: 1.8 },
  { id: 4, name: "史詩", mult: 1.9 },
  { id: 5, name: "傳奇", mult: 2.0 },
];

function openEquipModal(it, setObj) {
  const modal = document.getElementById("kiboModal");
  const box = document.getElementById("kiboModalBox");
  const lvs = Object.keys(it.mainLvs || {}).map(Number).sort((a,b) => a - b);
  const maxLv = lvs.length ? lvs[lvs.length - 1] : 0;
  const baseSteps = [0, 3, 6, 9, 12, 15].filter(x => it.mainLvs && it.mainLvs[String(x)] !== undefined);
  if (lvs.length && !baseSteps.includes(maxLv)) baseSteps.push(maxLv);
  const steps = baseSteps.sort((a,b) => a - b);
  if (steps.length && !steps.includes(eqEnhLv)) eqEnhLv = steps[steps.length - 1];
  eqStarLv = it.maxStar || 0;

  const rarityLabel = { "金": "金裝", "紫": "紫裝", "藍": "藍裝", "綠": "綠裝", "白": "白裝" };
  const renderEqModal = () => {
    const qObj = EQ_QUALITIES.find(q => q.id === eqQuality) || EQ_QUALITIES[4];
    const qMult = qObj.mult;
    const idx = steps.indexOf(eqEnhLv);
    const fillPct = steps.length > 1 ? (idx / (steps.length - 1)) * 100 : 100;
    const lvBtns = steps.map((lv, i) => {
      const cls = lv === eqEnhLv ? " active" : (i < idx ? " passed" : "");
      return `<button class="lv-btn${cls}" data-eqlv="${lv}">+${lv}</button>`;
    }).join("");
    const qualBtns = EQ_QUALITIES.map(q =>
      `<button class="eq-qual-btn q${q.id}${q.id === eqQuality ? " active" : ""}" data-eqq="${q.id}">${q.name}</button>`
    ).join("");

    // Star level bar (0..maxStar)
    let starBarHtml = "";
    if (it.maxStar > 0) {
      const stars = [];
      for (let s = 0; s <= it.maxStar; s++) stars.push(s);
      const sFill = (eqStarLv / it.maxStar) * 100;
      const sBtns = stars.map(s => {
        const cls = s === eqStarLv ? " active" : (s < eqStarLv ? " passed" : "");
        return `<button class="lv-btn${cls}" data-eqstar="${s}">${s}★</button>`;
      }).join("");
      starBarHtml = `
        <div class="lv-bar">
          <span class="lv-bar-lbl">⭐ 同調星級</span>
          <div class="lv-track-wrap">
            <div class="lv-track-bg"></div>
            <div class="lv-track-fill" style="width:calc((100% - 32px) * ${sFill / 100});"></div>
            ${sBtns}
          </div>
        </div>
      `;
    }

    // Entries list with live star calculation + expandable Lv.1~Lv.15 table
    const defs = EQUIPMENT.entryDefs || {};
    const entries = it.entries || [];
    let entriesHtml = "";
    if (entries.length) {
      const cards = entries.map(en => {
        const def = defs[en.id];
        if (!def) return "";
        // Determine active level at eqStarLv
        let activeLv = 0;
        en.steps.forEach(st => { if (st.star <= eqStarLv) activeLv = st.lv; });
        const unlockStar = en.steps[0] ? en.steps[0].star : 0;
        const routeStr = en.steps.map(st => `同調 ${st.star}★→Lv.${st.lv}`).join(" ／ ");
        const curDesc = activeLv > 0 ? (def.lvs[String(activeLv)] || "") : `同調 ${unlockStar}★ 解鎖此詞條`;
        const allLvKeys = Object.keys(def.lvs).map(Number).sort((a,b) => a - b);
        const rowsHtml = allLvKeys.map(lk => `
          <tr class="${lk === activeLv ? "cur-lv" : ""}">
            <td>Lv.${lk}</td>
            <td>${formatSkillDesc(def.lvs[String(lk)])}</td>
          </tr>
        `).join("");

        return `
          <div class="eq-entry-card">
            <div class="eq-entry-head">
              <span class="eq-entry-name">${def.name}</span>
              ${activeLv > 0
                ? `<span class="m-tag" style="color:#38bdf8;border-color:rgba(56,189,248,0.45);">Lv.${activeLv}</span>`
                : `<span class="m-tag" style="color:#94a3b8;">同調 ${unlockStar}★ 解鎖</span>`}
            </div>
            <div class="m-skill-desc" style="${activeLv === 0 ? "color:#64748b;" : ""}">${activeLv > 0 ? formatSkillDesc(curDesc) : curDesc}</div>
            <div class="eq-entry-route">${routeStr}</div>
            <details class="eq-entry-details">
              <summary><span>📊 Lv.1～Lv.${allLvKeys[allLvKeys.length - 1] || 1} 疊加效果表</span><span class="eq-det-arrow"></span></summary>
              <table class="eq-lv-table"><tbody>${rowsHtml}</tbody></table>
            </details>
          </div>
        `;
      }).join("");
      entriesHtml = `<div class="m-skill"><div class="m-skill-name"><span>✨ 專屬同調詞條（目前 ${eqStarLv}★）</span></div>${cards}</div>`;
    }

    const setHtml = setObj
      ? `<div class="m-skill"><div class="m-skill-name"><span>🧩 套裝效果：${setObj.name}</span></div><div class="m-skill-desc">${setObj.bonuses.map(b => `<div><b style="color:#fde047;">${b.count} 件套：</b>${formatSkillDesc(b.desc)}</div>`).join("")}</div></div>`
      : "";

    const wayHtml = it.ways && it.ways.length
      ? `<div class="m-skill"><div class="m-skill-name"><span>📍 取得途徑</span></div><div class="m-skill-desc">${it.ways.join(" ／ ")}</div></div>`
      : "";

    box.innerHTML = `
      <button class="modal-close" id="modalCloseBtn">✕</button>
      <div class="modal-head">
        ${it.img ? `<img src="${it.img}" alt="${it.name}" referrerpolicy="no-referrer" />` : ""}
        <div>
          <div class="modal-title">${it.name} <span class="eq-pill eq-p-${it.rarity}">${rarityLabel[it.rarity] || it.rarity}</span></div>
          <div class="modal-tags">
            ${it.elem ? renderElem(it.elem) : ""}
            ${it.slot ? `<span class="m-tag">${it.slot}</span>` : ""}
            ${setObj ? `<span class="m-tag" style="color:#7dd3fc;border-color:rgba(56,189,248,0.4);">套裝：${setObj.name}</span>` : '<span class="m-tag">獨立裝備</span>'}
            ${it.maxStar > 0 ? `<span class="m-tag" style="color:#fde047;">最高 ${it.maxStar}★</span>` : ""}
          </div>
        </div>
      </div>
      ${steps.length ? `
        <div class="eq-qual-bar">
          <span class="lv-bar-lbl">🏅 裝備品階</span>
          <div class="eq-qual-btns">${qualBtns}</div>
        </div>
        <div class="lv-bar">
          <span class="lv-bar-lbl">🎯 強化等級</span>
          <div class="lv-track-wrap">
            <div class="lv-track-bg"></div>
            <div class="lv-track-fill" style="width:calc((100% - 32px) * ${fillPct / 100});"></div>
            ${lvBtns}
          </div>
        </div>
      ` : ""}
      ${starBarHtml}
      <div class="m-skill-list">
        ${(it.mainAttr || it.elem || (it.mainAttrs && it.mainAttrs.length)) ? (() => {
          const parts = [];
          if (it.elem) {
            const rawEl = it.elemRaw && it.elemRaw[String(eqEnhLv)];
            const elPct = rawEl !== undefined ? (rawEl * qMult / 100) : (4.5 * (1 + 0.2 * eqEnhLv) * qMult);
            parts.push(`<span>${renderElem(it.elem)} <span class="hl-${it.elem}">${it.elem}屬性傷害增幅</span>：<span class="hl-num" style="font-size:17px;">+${elPct.toFixed(1)}%</span></span>`);
          }
          if (it.mainAttrs && it.mainAttrs.length) {
            it.mainAttrs.forEach(ma => {
              const rv = ma.raw && ma.raw[String(eqEnhLv)];
              if (rv === undefined) return;
              const valStr = ma.isPct ? `+${(rv * qMult / 100).toFixed(1)}%` : `+${Math.round(rv * qMult)}`;
              parts.push(`<span>${ma.name}：<span class="hl-num" style="font-size:17px;">${valStr}</span></span>`);
            });
          } else if (it.mainAttr) {
            const curVal = (it.mainLvs && it.mainLvs[String(eqEnhLv)]) || "";
            parts.push(`<span>${it.mainAttr.replace("%","")}：<span class="hl-num" style="font-size:17px;">${curVal}</span></span>`);
          }
          return `<div class="m-skill"><div class="m-skill-name"><span>📊 主屬性（+${eqEnhLv} · ${qObj.name}）</span></div><div class="m-skill-desc" style="display:flex;flex-wrap:wrap;gap:16px;align-items:center;">${parts.join("")}</div></div>`;
        })() : ""}
        ${entriesHtml}
        ${setHtml}
        ${wayHtml}
      </div>
    `;
    box.querySelector("#modalCloseBtn").onclick = () => modal.classList.add("hidden");
    box.querySelectorAll("[data-eqq]").forEach(btn => {
      btn.onclick = () => { eqQuality = Number(btn.dataset.eqq); renderEqModal(); };
    });
    box.querySelectorAll("[data-eqlv]").forEach(btn => {
      btn.onclick = () => { eqEnhLv = Number(btn.dataset.eqlv); renderEqModal(); };
    });
    box.querySelectorAll("[data-eqstar]").forEach(btn => {
      btn.onclick = () => { eqStarLv = Number(btn.dataset.eqstar); renderEqModal(); };
    });
  };
  renderEqModal();
  modal.classList.remove("hidden");
}

function renderEquipPage(list) {
  const bar = document.createElement("div");
  bar.className = "eq-toolbar";
  const rarityLabel = { "金": "金裝", "紫": "紫裝", "藍": "藍裝", "綠": "綠裝", "白": "白裝" };
  const filters = [
    ["all", "全部 (147)"], ["金", "🟡 金裝 (96)"], ["紫", "🟣 紫裝 (26)"],
    ["藍", "🔵 藍裝 (10)"], ["綠", "🟢 綠裝 (10)"], ["白", "⚪ 白裝 (5)"]
  ];
  bar.innerHTML = filters.map(([k, lbl]) =>
    `<button class="btn${eqRarityFilter === k ? " active" : ""}" data-eqr="${k}">${lbl}</button>`
  ).join("");
  bar.querySelectorAll("[data-eqr]").forEach(b => {
    b.onclick = () => { eqRarityFilter = b.dataset.eqr; render(); };
  });
  list.appendChild(bar);

  // Quality tier explanation card above weapons
  const qGuide = document.createElement("div");
  qGuide.className = "eq-qual-guide";
  qGuide.innerHTML = `
    <div class="eq-qual-guide-title">🏅 裝備品質與強度倍率對照</div>
    <div class="eq-qual-guide-desc">裝備打造或掉落時會隨機獲得 5 種品階，品階直接決定強化後的<b>主屬性</b>與<b>元素傷害增幅</b>倍率（每高一階 +10%，副詞條僅與同調星級有關）。點擊下方任一裝備即可自由切換品階與強化等級查看數值。</div>
    <table class="eq-qual-tbl">
      <thead>
        <tr>
          <th>品階</th>
          <th>實際倍率</th>
          <th>以「曠野烈陽 +12」為例（火傷 / 攻擊力）</th>
        </tr>
      </thead>
      <tbody>
        <tr><td><span class="eq-qbadge q1">新手</span></td><td><span class="hl-num">× 1.6</span>（+60%）</td><td>+24.5% / +20.4%</td></tr>
        <tr><td><span class="eq-qbadge q2">進階</span></td><td><span class="hl-num">× 1.7</span>（+70%）</td><td>+26.0% / +21.7%</td></tr>
        <tr><td><span class="eq-qbadge q3">精良</span></td><td><span class="hl-num">× 1.8</span>（+80%）</td><td>+27.5% / +23.0%</td></tr>
        <tr><td><span class="eq-qbadge q4">史詩</span></td><td><span class="hl-num">× 1.9</span>（+90%）</td><td>+29.1% / +24.2%</td></tr>
        <tr><td><span class="eq-qbadge q5">傳奇</span></td><td><span class="hl-num" style="color:#fde047;">× 2.0</span>（+100%）</td><td><b style="color:#fde047;">+30.6% / +25.5%</b></td></tr>
      </tbody>
    </table>
  `;
  list.appendChild(qGuide);

  const matchR = (it) => eqRarityFilter === "all" || it.rarity === eqRarityFilter;

  const makeItemCard = (it, setObj) => {
    const div = document.createElement("div");
    div.className = "eq-item eq-r-" + it.rarity;
    const elemBadge = it.elem && ELEM_ICONS[it.elem]
      ? `<img class="eq-elem-icon" src="${ELEM_ICONS[it.elem]}" alt="${it.elem}" title="${it.elem}屬性" />`
      : "";
    div.innerHTML = `
      ${elemBadge}
      <img src="${it.img}" alt="${it.name}" loading="lazy" referrerpolicy="no-referrer" />
      <div class="eq-name">${it.name}</div>
      <div class="eq-meta">
        <span class="eq-pill eq-p-${it.rarity}">${rarityLabel[it.rarity] || it.rarity}</span>
        ${it.slot ? `<span>${it.slot}</span>` : ""}
        ${it.maxStar > 0 ? `<span style="color:#fde047;">★${it.maxStar}</span>` : ""}
      </div>
    `;
    div.onclick = () => openEquipModal(it, setObj);
    return div;
  };

  const topWeapons = EQUIPMENT.loose.filter(it => it.slot === "武器" && (it.rarity === "金" || it.rarity === "紫") && matchR(it));
  if (topWeapons.length) {
    const wCard = document.createElement("div");
    wCard.className = "eq-set-card";
    wCard.innerHTML = `
      <div class="eq-set-head">
        <span class="eq-set-title">⚔️ 功能性武器散件</span>
      </div>
      <div class="eq-grid"></div>
    `;
    const wGrid = wCard.querySelector(".eq-grid");
    topWeapons.forEach(it => wGrid.appendChild(makeItemCard(it, null)));
    list.appendChild(wCard);
  }

  EQUIPMENT.sets.forEach(s => {
    const items = s.items.filter(matchR);
    if (!items.length) return;
    const card = document.createElement("div");
    card.className = "eq-set-card";
    card.innerHTML = `
      <div class="eq-set-head">
        <span class="eq-set-title">🧩 ${s.name}</span>
      </div>
      <div class="eq-bonus-list">
        ${s.bonuses.map(b => `<div class="eq-bonus"><b class="eq-cnt">${b.count} 件套</b>${formatSkillDesc(b.desc)}</div>`).join("")}
      </div>
      <div class="eq-grid"></div>
    `;
    const grid = card.querySelector(".eq-grid");
    items.forEach(it => grid.appendChild(makeItemCard(it, s)));
    list.appendChild(card);
  });

  const loose = EQUIPMENT.loose.filter(it => !(it.slot === "武器" && (it.rarity === "金" || it.rarity === "紫")) && matchR(it));
  if (loose.length) {
    const card = document.createElement("div");
    card.className = "eq-set-card";
    card.innerHTML = `
      <div class="eq-set-head">
        <span class="eq-set-title">🗡️ 獨立散件</span>
      </div>
      <div class="eq-grid"></div>
    `;
    const grid = card.querySelector(".eq-grid");
    loose.forEach(it => grid.appendChild(makeItemCard(it, null)));
    list.appendChild(card);
  }
}

function formatSkillDesc(text) {
  if (!text) return "";
  let s = text;
  // Colorize element damage & element marks
  s = s.replace(/([火水冰雷木風地光暗無])(屬性傷害|屬性超限傷害|屬性|印記)/g, '<span class="hl-$1">$1$2</span>');
  // Highlight numeric multipliers & durations
  s = s.replace(/(\d+(?:\.\d+)?%|\d+(?:\.\d+)?秒)/g, '<span class="hl-num">$1</span>');
  // Highlight partner / team buff clauses until sentence end, stopping before self-conditions or follow-up attack clauses
  s = s.replace(/((?:(?:立刻解除|提高|恢復|使|為)(?:自身[及與和]|自身外|周圍|附近|範圍內|領域內)?)?(?:<span class="hl-[^"]+">[^<]+<\/span>)?(?:搭檔|友方全體|友方|隊伍|全隊)(?:(?!，(?:本奇波|賦予者|並|同時|隨後|對敵方))[^。；！])*)/g, '<span class="hl-team">$1</span>');
  // Highlight special buff stack definitions like 「緣」：每層使持有者...
  s = s.replace(/(「[^」]+」：(?:(?!，(?:本奇波|賦予者|並|同時|隨後|對敵方))[^。；！])*持有者(?:(?!，(?:本奇波|賦予者|並|同時|隨後|對敵方))[^。；！])*)/g, '<span class="hl-team">$1</span>');
  // Highlight enemy debuff clauses (e.g. 賦予敵方「...」效果，使敵方... / 使敵方...降低/提高)
  s = s.replace(/((?:賦予(?:目標|敵方)「[^」]+」效果(?:，使(?:目標|敵方)[^。；！]*)?|使(?:目標|敵方)(?:受到的|攻擊力|防禦力|抗性|移動速度|速度|暴擊)[^。；！]*)(?:(?!，(?:本奇波|賦予者|並|同時|隨後))[^。；！])*)/g, '<span class="hl-debuff">$1</span>');
  return s;
}

let modalSkillLv = 5;

function openKiboModal(k) {
  const modal = document.getElementById("kiboModal");
  const box = document.getElementById("kiboModalBox");
  const skData = KIBO_SKILLS[(k.num || "").toUpperCase()] || KIBO_SKILLS[k.name] || null;
  const stage = (skData && skData.stage) || k.stage || "";
  const race = (skData && skData.race) || "";
  const skills = (skData && skData.skills) || [];

  const renderModalContent = () => {
    const fillPct = ((modalSkillLv - 1) / 4) * 100;
    const lvBtns = [1, 2, 3, 4, 5].map(lv => {
      const cls = modalSkillLv === lv ? " active" : (lv < modalSkillLv ? " passed" : "");
      return `<button class="lv-btn${cls}" data-lv="${lv}">Lv.${lv}</button>`;
    }).join("");

    const skillsHtml = skills.length
      ? skills.map(sk => {
          const descText = (sk.levels && sk.levels[String(modalSkillLv)]) || sk.desc || "";
          const hasTeam = /(搭檔|友方|隊伍|全隊)/.test(descText);
          const hasDebuff = /(賦予(?:目標|敵方)「|使(?:目標|敵方)(?:受到的|攻擊力|防禦力|抗性|移動速度|速度|暴擊))/.test(descText);
          return `
            <div class="m-skill">
              <div class="m-skill-name">
                <span>${sk.name}</span>
                <span class="m-tag" style="font-size:11px;padding:1px 7px;color:#38bdf8;border-color:rgba(56,189,248,0.35);">Lv.${modalSkillLv}</span>
                ${hasTeam ? '<span class="m-skill-badge">★ 隊伍／搭檔加成</span>' : ''}
                ${hasDebuff ? '<span class="m-skill-debuff">▼ 敵方減益</span>' : ''}
              </div>
              <div class="m-skill-desc">${formatSkillDesc(descText)}</div>
            </div>
          `;
        }).join("")
      : '<div style="color:#94a3b8;font-size:14px;padding:12px 0;">尚無此奇波的戰鬥技能資料</div>';

    box.innerHTML = `
      <button class="modal-close" id="modalCloseBtn">✕</button>
      <div class="modal-head">
        ${k.img ? `<img src="${k.img}" alt="${k.name}" referrerpolicy="no-referrer" />` : ""}
        <div>
          <div class="modal-title">${k.name} <span class="modal-num">${k.num || ""}</span></div>
          <div class="modal-tags">
            ${(k.elem || []).map(renderElem).join("")}
            ${stage ? `<span class="m-tag">${stage}</span>` : ""}
            ${race ? `<span class="m-tag">${race}</span>` : ""}
          </div>
        </div>
      </div>
      ${skills.length ? `
        <div class="lv-bar">
          <span class="lv-bar-lbl">🎯 技能等級</span>
          <div class="lv-track-wrap">
            <div class="lv-track-bg"></div>
            <div class="lv-track-fill" style="width:calc((100% - 32px) * ${fillPct / 100});"></div>
            ${lvBtns}
          </div>
        </div>
      ` : ""}
      <div class="m-skill-list">${skillsHtml}</div>
    `;
    box.querySelector("#modalCloseBtn").onclick = () => modal.classList.add("hidden");
    box.querySelectorAll(".lv-btn").forEach(btn => {
      btn.onclick = () => {
        modalSkillLv = Number(btn.dataset.lv);
        renderModalContent();
      };
    });
  };

  renderModalContent();
  modal.classList.remove("hidden");
}

document.getElementById("kiboModal").onclick = (e) => {
  if (e.target.id === "kiboModal") e.target.classList.add("hidden");
};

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
let selectedElem = "火";
let enemyElems = [];

const ELEM_RULES = {
  "火": { strong: ["冰", "木"], weak: ["水", "地"], color: "#ff6b6b" },
  "冰": { strong: ["木", "雷"], weak: ["火", "風"], color: "#22d3ee" },
  "木": { strong: ["風", "水"], weak: ["火", "冰"], color: "#a3e635" },
  "風": { strong: ["地", "冰"], weak: ["雷", "木"], color: "#fb923c" },
  "地": { strong: ["雷", "火"], weak: ["風", "水"], color: "#d97742" },
  "雷": { strong: ["水", "風"], weak: ["地", "冰"], color: "#818cf8" },
  "水": { strong: ["火", "地"], weak: ["雷", "木"], color: "#60a5fa" },
  "光": { strong: ["暗"], weak: ["暗"], color: "#facc15" },
  "暗": { strong: ["光"], weak: ["光"], color: "#c084fc" },
  "無": { strong: [], weak: [], color: "#94a3b8" }
};
const RING_ELEMS = ["火", "冰", "木", "風", "地", "雷", "水"];

function renderElemPage(list) {
  const wrap = document.createElement("div");
  wrap.className = "elem-page";

  // 1. Build interactive 7-node SVG ring
  const cx = 200, cy = 185, R = 132;
  const pos = {};
  RING_ELEMS.forEach((e, i) => {
    const ang = -Math.PI / 2 + (i * 2 * Math.PI) / 7;
    pos[e] = { x: cx + R * Math.cos(ang), y: cy + R * Math.sin(ang) };
  });

  const cur = ELEM_RULES[selectedElem];
  let edgesSvg = "";
  if (RING_ELEMS.includes(selectedElem)) {
    // Draw subtle base ring
    for (let i = 0; i < 7; i++) {
      const a = pos[RING_ELEMS[i]], b = pos[RING_ELEMS[(i + 1) % 7]];
      edgesSvg += `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="rgba(148,163,184,0.16)" stroke-width="1.5" />`;
    }
    const drawArrow = (from, to, color, dashed) => {
      const p1 = pos[from], p2 = pos[to];
      const dx = p2.x - p1.x, dy = p2.y - p1.y;
      const dist = Math.hypot(dx, dy);
      const sx = p1.x + (dx / dist) * 30, sy = p1.y + (dy / dist) * 30;
      const ex = p2.x - (dx / dist) * 33, ey = p2.y - (dy / dist) * 33;
      const marker = color === "#22c55e" ? "url(#arrGreen)" : "url(#arrRed)";
      return `<line x1="${sx.toFixed(1)}" y1="${sy.toFixed(1)}" x2="${ex.toFixed(1)}" y2="${ey.toFixed(1)}" stroke="${color}" stroke-width="3" ${dashed ? 'stroke-dasharray="6,4"' : ""} marker-end="${marker}" />`;
    };
    cur.strong.forEach(t => { edgesSvg += drawArrow(selectedElem, t, "#22c55e", false); });
    cur.weak.forEach(s => { edgesSvg += drawArrow(s, selectedElem, "#ef4444", true); });
  } else {
    for (let i = 0; i < 7; i++) {
      const a = pos[RING_ELEMS[i]], b = pos[RING_ELEMS[(i + 1) % 7]];
      edgesSvg += `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="rgba(148,163,184,0.14)" stroke-width="1.5" />`;
    }
  }

  let nodesSvg = "";
  RING_ELEMS.forEach(e => {
    const p = pos[e];
    const isSel = e === selectedElem;
    const isRel = isSel || cur.strong.includes(e) || cur.weak.includes(e);
    const op = (!RING_ELEMS.includes(selectedElem) || isRel) ? 1 : 0.32;
    const stroke = isSel ? "#38bdf8" : (cur.strong.includes(e) ? "#22c55e" : (cur.weak.includes(e) ? "#ef4444" : "#475569"));
    const sw = isSel ? 4 : (isRel ? 3 : 1.5);
    const ic = ELEM_ICONS[e] || "";
    nodesSvg += `
      <g class="elem-node" data-elem="${e}" opacity="${op}">
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="26" fill="#1e293b" stroke="${stroke}" stroke-width="${sw}" />
        ${ic ? `<image href="${ic}" x="${(p.x - 16).toFixed(1)}" y="${(p.y - 19).toFixed(1)}" width="32" height="32" />` : ""}
        <text x="${p.x.toFixed(1)}" y="${(p.y + 22).toFixed(1)}" text-anchor="middle" fill="#f8fafc" font-size="12" font-weight="bold">${e}</text>
      </g>
    `;
  });

  // Detail panel for selectedElem
  const strongChips = cur.strong.length ? cur.strong.map(renderElem).join("") : `<span style="color:#94a3b8;font-size:13px;">無剋制對象</span>`;
  const weakChips = cur.weak.length ? cur.weak.map(renderElem).join("") : `<span style="color:#94a3b8;font-size:13px;">無被剋屬性</span>`;

  // 2. Enemy Weakness Calculator
  const allElems = Object.keys(ELEM_RULES);
  const calcBtnsHtml = allElems.map(e => `
    <button class="elem-pill-btn${enemyElems.includes(e) ? " active" : ""}" data-enemy="${e}">
      ${ELEM_ICONS[e] ? `<img src="${ELEM_ICONS[e]}" alt="${e}" />` : ""}${e}
    </button>
  `).join("");

  let calcResHtml = `<div style="color:#94a3b8;font-size:13px;">請點選上方 1～2 個敵人屬性，系統會自動計算最佳出戰屬性與避開屬性。</div>`;
  if (enemyElems.length > 0) {
    const scores = {};
    allElems.forEach(att => {
      if (att === "無") return;
      let sc = 0;
      enemyElems.forEach(def => {
        if (ELEM_RULES[att].strong.includes(def)) sc += 1;
        if (ELEM_RULES[att].weak.includes(def)) sc -= 1;
      });
      scores[att] = sc;
    });
    const best2 = allElems.filter(e => scores[e] >= 2);
    const best1 = allElems.filter(e => scores[e] === 1);
    const avoid = allElems.filter(e => scores[e] <= -1);
    calcResHtml = `
      <div class="calc-res">
        <div class="elem-detail-row strong" style="margin:0;">
          <div class="ed-lbl">🔥 推薦出戰（剋制增傷）</div>
          <div class="elem-chips">
            ${best2.map(e => `<span style="display:inline-flex;align-items:center;gap:4px;">${renderElem(e)}<b style="color:#4ade80;font-size:11px;">雙剋</b></span>`).join("")}
            ${best1.map(renderElem).join("")}
            ${(!best2.length && !best1.length) ? `<span style="color:#94a3b8;font-size:13px;">無特別剋制（任選即可）</span>` : ""}
          </div>
        </div>
        <div class="elem-detail-row weak" style="margin:0;">
          <div class="ed-lbl">⚠️ 建議避開（被剋減傷）</div>
          <div class="elem-chips">
            ${avoid.length ? avoid.map(renderElem).join("") : `<span style="color:#94a3b8;font-size:13px;">無被剋風險</span>`}
          </div>
        </div>
      </div>
    `;
  }

  // 3. Full Table
  const tableRows = allElems.map(e => {
    const r = ELEM_RULES[e];
    return `
      <tr class="${e === selectedElem ? "active-row" : ""}" data-row-elem="${e}">
        <td>${renderElem(e)}</td>
        <td><div class="elem-chips">${r.strong.length ? r.strong.map(renderElem).join("") : `<span style="color:#64748b;">—</span>`}</div></td>
        <td><div class="elem-chips">${r.weak.length ? r.weak.map(renderElem).join("") : `<span style="color:#64748b;">—</span>`}</div></td>
      </tr>
    `;
  }).join("");

  wrap.innerHTML = `
    <div class="elem-top-grid">
      <div class="elem-panel">
        <h2>🔄 互動式屬性相剋圓盤</h2>
        <div class="ep-sub">點擊任意屬性查看剋制方向（7 大元素各自剋 2、被 2 剋；光暗互剋；無屬性不參與相剋）</div>
        <div class="elem-svg-wrap">
          <svg class="elem-svg" viewBox="0 0 400 370">
            <defs>
              <marker id="arrGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#22c55e" />
              </marker>
              <marker id="arrRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#ef4444" />
              </marker>
            </defs>
            ${edgesSvg}
            ${nodesSvg}
          </svg>
          <div class="elem-legend">
            <span><b style="color:#22c55e;">━━▶</b> 剋制 (+25% 傷害)</span>
            <span><b style="color:#ef4444;">- - ▶</b> 被剋 (-25% 傷害)</span>
          </div>
          <div class="elem-extras">
            <div style="display:flex;align-items:center;gap:8px;">
              <button class="elem-pill-btn${selectedElem === "光" ? " active" : ""}" data-elem="光">${ELEM_ICONS["光"] ? `<img src="${ELEM_ICONS["光"]}" />` : ""}光</button>
              <span style="color:#facc15;font-weight:bold;">⇄ 互剋</span>
              <button class="elem-pill-btn${selectedElem === "暗" ? " active" : ""}" data-elem="暗">${ELEM_ICONS["暗"] ? `<img src="${ELEM_ICONS["暗"]}" />` : ""}暗</button>
            </div>
            <button class="elem-pill-btn${selectedElem === "無" ? " active" : ""}" data-elem="無">${ELEM_ICONS["無"] ? `<img src="${ELEM_ICONS["無"]}" />` : ""}無（無相剋）</button>
          </div>
        </div>
      </div>

      <div class="elem-panel">
        <div class="elem-detail-head">
          ${ELEM_ICONS[selectedElem] ? `<img src="${ELEM_ICONS[selectedElem]}" alt="${selectedElem}" />` : ""}
          <div>
            <div class="ed-name" style="color:${cur.color};">${selectedElem} 屬性</div>
            <div style="font-size:12px;color:#94a3b8;">目前選取的相剋關係</div>
          </div>
        </div>
        <div class="elem-detail-row strong">
          <div class="ed-lbl">⚔️ 剋制對象（我方攻擊 +25%）</div>
          <div class="elem-chips">${strongChips}</div>
        </div>
        <div class="elem-detail-row weak">
          <div class="ed-lbl">🛡️ 被剋屬性（攻擊對方 -25%／受擊較痛）</div>
          <div class="elem-chips">${weakChips}</div>
        </div>
        <div class="elem-detail-row neutral" style="margin-bottom:0;">
          <div class="ed-lbl">💡 機制重點</div>
          <div class="elem-detail-note">
            • 剋制增傷 <b>+25%</b>、被剋減傷 <b>-25%</b>。<br>
            • <b>光 ⇄ 暗</b> 為雙向互剋（雙方互打皆享增傷）。<br>
            • <b>無屬性</b> 不剋制任何屬性，也不會被剋制。
          </div>
        </div>
      </div>
    </div>

    <div class="elem-panel">
      <h2>🎯 敵人弱點速查器（支援單／雙屬性）</h2>
      <div class="ep-sub">點選敵人或 Boss 的屬性（最多可複選 2 個，再點一次可取消）</div>
      <div class="calc-btns">${calcBtnsHtml}</div>
      ${calcResHtml}
    </div>

    <div class="elem-panel">
      <h2>📋 屬性相剋一覽表</h2>
      <div class="ep-sub">點擊任一列可聯動高亮上方圓盤</div>
      <table class="elem-table">
        <thead>
          <tr><th>屬性</th><th>⚔️ 剋制（打誰痛）</th><th>🛡️ 被剋（怕誰打）</th></tr>
        </thead>
        <tbody>${tableRows}</tbody>
      </table>
    </div>
  `;

  wrap.querySelectorAll("[data-elem]").forEach(el => {
    el.onclick = () => { selectedElem = el.dataset.elem; render(); };
  });
  wrap.querySelectorAll("[data-row-elem]").forEach(el => {
    el.onclick = () => { selectedElem = el.dataset.rowElem; render(); };
  });
  wrap.querySelectorAll("[data-enemy]").forEach(el => {
    el.onclick = () => {
      const e = el.dataset.enemy;
      if (enemyElems.includes(e)) {
        enemyElems = enemyElems.filter(x => x !== e);
      } else {
        if (enemyElems.length >= 2) enemyElems.shift();
        enemyElems.push(e);
      }
      render();
    };
  });

  list.appendChild(wrap);
}

function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify([...owned]));
}

function render() {
  const q = document.getElementById("search").value.trim().toLowerCase();
  const list = document.getElementById("list");
  list.innerHTML = "";
  let totalKibos = 0, ownedKibos = 0;

  if (section === "equip") {
    renderEquipPage(list);
    return;
  }

  if (section === "elem") {
    renderElemPage(list);
    return;
  }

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
            <div class="kibo" data-kibo-name="${k.name}">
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
          <span class="badge b-home">${h.count.replace(/(\d+)/g, '<span class="cnt-num">$1</span>')}</span>
        </div>
        <div class="home-pick">${h.pick}</div>
        <div>
          <div class="home-sec-title">🎯 所需技能</div>
          <div class="home-skills">${skillsHtml}</div>
        </div>
        ${kibosHtml}
      `;
      card.querySelectorAll(".kibo[data-kibo-name]").forEach(el => {
        el.onclick = () => { const k = KIBO_BY_NAME[el.dataset.kiboName]; if (k) openKiboModal(k); };
      });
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
      card.querySelector(".kibo").onclick = () => openKiboModal(b);
      list.appendChild(card);
    });
    document.getElementById("stats").textContent = `好感度6專屬奇波：共 ${EXTRA.bond.length} 位角色`;
    return;
  }

  if (filter === "hatch") {
    const ghostChain = EXTRA.egg.filter(eg => ["NO.157", "NO.158", "NO.159"].includes(eg.num));
    const otherEggs = EXTRA.egg.filter(eg => !["NO.157", "NO.158", "NO.159"].includes(eg.num));

    if (ghostChain.length > 0) {
      const hay = ghostChain.map(eg => eg.num + " " + eg.name + " " + eg.elem.join(" ") + " 閃耀奇波蛋").join(" ").toLowerCase();
      if (!q || hay.includes(q)) {
        const card = document.createElement("div");
        card.className = "chain-card";
        card.innerHTML = `<div class="chain-head"><span class="badge b-hatch">🥚 只能孵蛋（所有閃耀奇波蛋有機率孵出）</span></div>`;
        const flow = document.createElement("div");
        flow.className = "chain-flow";
        const stages = { "NO.157": "幼年期", "NO.158": "成長期", "NO.159": "成熟期" };
        ghostChain.forEach((eg, idx) => {
          const div = document.createElement("div");
          div.className = "kibo";
          div.innerHTML = `
            <img src="${eg.img}" alt="${eg.name}" />
            <div class="num">${eg.num} · ${stages[eg.num] || ""}</div>
            <div class="name">${eg.name}</div>
            <div class="elems">${eg.elem.map(renderElem).join("")}</div>
          `;
          div.onclick = () => openKiboModal(eg);
          flow.appendChild(div);
          if (idx < ghostChain.length - 1) {
            const arr = document.createElement("div");
            arr.className = "arrow";
            arr.innerHTML = `<div>━━▶</div>`;
            flow.appendChild(arr);
          }
        });
        card.appendChild(flow);
        list.appendChild(card);
      }
    }

    otherEggs.forEach(eg => {
      const hay = (eg.num + " " + eg.name + " " + eg.elem.join(" ") + " " + eg.note).toLowerCase();
      if (q && !hay.includes(q)) return;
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
      card.querySelector(".kibo").onclick = () => openKiboModal(eg);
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
      card.querySelector(".kibo").onclick = () => openKiboModal(st);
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
      if (meta.tags.includes("legend")) head.innerHTML += '<span class="badge b-legend">👑 傳說（每週二選一・只能抓1隻）</span>';
      if (meta.tags.includes("weekly")) head.innerHTML += '<span class="badge b-weekly">✨ 每週稀有（每週限抓各2隻・週一／週四刷新）</span>';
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
        div.onclick = () => openKiboModal(it);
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
    document.getElementById("controlsBar").classList.toggle("hidden", !isPokedex);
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

with open(os.path.join(out_dir, "data", "kibo_skills.json"), "r", encoding="utf-8") as f:
    kibo_skills = json.load(f)

with open(os.path.join(out_dir, "data", "equipment.json"), "r", encoding="utf-8") as f:
    equipment_data = json.load(f)

html_final = (
    html_template
    .replace("__DATA__", json.dumps(chains, ensure_ascii=False))
    .replace("__EXTRA__", json.dumps(extra_data, ensure_ascii=False))
    .replace("__ELEM_ICONS__", json.dumps(elem_icons, ensure_ascii=False))
    .replace("__HOME_GUIDE__", json.dumps(home_guide, ensure_ascii=False))
    .replace("__KIBO_SKILLS__", json.dumps(kibo_skills, ensure_ascii=False))
    .replace("__EQUIPMENT__", json.dumps(equipment_data, ensure_ascii=False))
)
with open(out_html, "w", encoding="utf-8") as f:
    f.write(html_final)
print("Generated HTML:", out_html, "Chains:", len(chains))
