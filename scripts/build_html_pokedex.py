import json, re, os

# 網站資料夾 = 這支腳本的上一層；repo 以外的來源檔路徑放在 scripts/local_paths.json（不上傳）
SITE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_paths.json"), "r", encoding="utf-8") as f:
    LOCAL = json.load(f)

with open(LOCAL["bwiki_kibo_html"], "r", encoding="utf-8") as f:
    raw = f.read()

# Reuse the sc2tc map from build_pokedex.py
with open(LOCAL["sc2tc_source"], "r", encoding="utf-8") as f:
    bp_code = f.read()

ns = {}
exec(bp_code.split("def to_tc")[0] + "\ndef to_tc(s): return s.translate(sc2tc)\n", ns)
to_tc = ns["to_tc"]

extra_fix = {
    "託纳": "托納", "鬆野鹿": "松野鹿", "萤": "螢", "噼啪": "劈啪",
    "鳐": "鰩", "鸮": "鴞", "鲁": "魯", "鲨": "鯊", "角斗蜥": "角鬥蜥", "库": "庫", "牦": "犛"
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
patch_path = os.path.join(SITE_DIR, "data", "official_kibo_patch.json")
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

out_dir = SITE_DIR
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
  .wrap { width: 96%; max-width: 1920px; margin: 0 auto; }
  h1 { margin: 0 0 6px; font-size: 26px; background: linear-gradient(90deg, #38bdf8, #a78bfa); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .sub { color: var(--muted); font-size: 13px; margin-bottom: 14px; }
  .main-tabs { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; border-bottom: 2px solid var(--border); padding-bottom: 12px; }
  .main-tab { padding: 10px 18px; border-radius: 10px; border: 1px solid var(--border); background: var(--card); color: #cbd5e1; cursor: pointer; font-size: 15px; font-weight: bold; transition: .15s; }
  .main-tab:hover { border-color: var(--accent); color: #fff; }
  .main-tab.active { background: linear-gradient(90deg, #0284c7, #2563eb); border-color: #38bdf8; color: #fff; box-shadow: 0 2px 10px rgba(2,132,199,0.35); }
  .main-tab-link { padding: 10px 18px; border-radius: 10px; border: 1px solid var(--border); background: var(--card); color: #cbd5e1; font-size: 15px; font-weight: bold; text-decoration: none; transition: .15s; }
  .main-tab-link:hover { border-color: var(--accent); color: #fff; }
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
  .badge { font-size: 14px; padding: 3px 10px; border-radius: 999px; font-weight: bold; }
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
  /* 家園放置表：一個工種一行（工種｜放置｜所需技能｜推薦奇波） */
  .hp { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 20px 24px 8px; }
  .hp-title { margin: 0 0 10px; font-size: 22px; color: #f8fafc; }
  .hp-rules { margin: 0 0 14px; padding-left: 20px; font-size: 15px; line-height: 1.8; color: #f1f5f9; }
  .hp-rules b { color: #fde047; }
  .hp { padding-bottom: 20px; }
  .hp-list { display: flex; flex-direction: column; gap: 14px; }
  .hp-card { display: flex; gap: 20px; align-items: center; border: 2px solid var(--jc); border-radius: 14px; padding: 14px 18px; background: linear-gradient(90deg, rgba(15,23,42,0.85), rgba(15,23,42,0.55)); box-shadow: inset 4px 0 0 var(--jc); }
  .hp-kibos { display: flex; gap: 12px; flex-shrink: 0; width: 324px; }
  .hp-kb { width: 100px; text-align: center; }
  .hp-kb img, .hp-kb .ph { width: 96px; height: 96px; display: block; margin: 0 auto; border-radius: 12px; border: 2px solid var(--jc); background: #0f172a; }
  .hp-kb .ph { display: flex; align-items: center; justify-content: center; font-size: 36px; color: var(--jc); border-style: dashed; }
  .hp-kb b { display: block; margin-top: 6px; font-size: 15.5px; color: #f8fafc; }
  .hp-kb span { display: block; font-size: 13px; color: #e2e8f0; }
  .hp-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 10px; }
  .hp-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .hp-head img { width: 36px; height: 36px; }
  .hp-name { font-size: 21px; color: #f8fafc; }
  .hp-cnt { background: var(--jc); color: #0f172a; font-weight: 900; font-size: 16px; border-radius: 8px; padding: 0 10px; line-height: 30px; }
  .hp-cnt b { font-size: 21px; }
  .hp-extra { font-size: 14px; color: #f1f5f9; }
  .hp-off { font-size: 13.5px; font-weight: bold; color: #1c1917; background: #fb923c; border-radius: 999px; padding: 2px 10px; }
  .hp-skills { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  @media (max-width: 1100px) { .hp-skills { grid-template-columns: 1fr; } }
  .hp-sk { display: flex; gap: 12px; align-items: center; border: 2px solid var(--lc); border-radius: 10px; padding: 9px 12px; background: rgba(15,23,42,0.75); }
  .hp-sk .sk-badge { width: 44px; height: 50px; }
  .hp-sk .sk-badge img { width: 24px; height: 24px; position: relative; }
  .hp-sk .sk-badge b { right: 7px; bottom: 8px; font-size: 10.5px; }
  .hp-sk-body { min-width: 0; }
  .hp-sk-body small { display: block; font-size: 12.5px; font-weight: bold; color: var(--lc); }
  .hp-sk-name { font-size: 16.5px; font-weight: bold; color: #f8fafc; }
  .hp-sk-desc { font-size: 14px; line-height: 1.55; color: #f1f5f9; }
  .hp-sk-vals { font-size: 13px; color: #e2e8f0; margin-top: 2px; }
  .hp-sk-vals i { font-style: normal; font-weight: bold; }
  @media (max-width: 760px) {
    .hp-card { flex-direction: column; align-items: stretch; padding: 12px; }
    .hp-kibos { width: auto; flex-wrap: wrap; justify-content: center; order: 2; }
  }
  .home-card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; display: flex; flex-direction: column; gap: 14px; }
  .home-head { display: flex; align-items: center; gap: 12px; padding-bottom: 12px; border-bottom: 1px solid rgba(51,65,85,0.75); flex-wrap: wrap; }
  .home-icon { width: 38px; height: 38px; object-fit: contain; display: block; }
  .home-title { font-size: 19px; font-weight: bold; color: #f8fafc; letter-spacing: 0.5px; }
  .home-head .b-home { margin-left: auto; }
  .home-pick { font-size: 14px; line-height: 1.65; color: #e2e8f0; background: rgba(15,23,42,0.55); border-left: 3px solid #38bdf8; border-radius: 0 8px 8px 0; padding: 9px 13px; }
  .home-sec-title { font-size: 14.5px; font-weight: bold; color: #f1f5f9; letter-spacing: 0.4px; margin-bottom: 9px; }
  .home-skills { display: flex; flex-direction: column; gap: 10px; }
  .skill-card { background: rgba(15,23,42,0.52); border: 1px solid rgba(51,65,85,0.85); border-radius: 10px; padding: 10px 13px; display: flex; align-items: center; gap: 12px; }
  .skill-card img { width: 48px; height: 48px; object-fit: contain; flex-shrink: 0; border-radius: 8px; background: rgba(30,41,59,0.8); padding: 4px; border: 1px solid rgba(148,163,184,0.25); }
  .skill-card .sk-body { min-width: 0; flex: 1; }
  .skill-card .sk-label { font-size: 15.5px; font-weight: bold; color: #fde68a; margin-bottom: 3px; }
  .skill-card .sk-desc { font-size: 14.5px; line-height: 1.6; color: #f1f5f9; }
  /* 家園技能等級色：Lv1 藍、Lv2 紫、Lv3 金（對照遊戲截圖） */
  .skill-card.lv1 { --lc: #60a5fa; --lbg: rgba(30,58,138,0.40); }
  .skill-card.lv2 { --lc: #c084fc; --lbg: rgba(88,28,135,0.40); }
  .skill-card.lv3 { --lc: #facc15; --lbg: rgba(113,63,18,0.42); }
  .skill-card[class*="lv"] { border: 1.5px solid var(--lc); background: linear-gradient(135deg, var(--lbg), rgba(15,23,42,0.6)); }
  .skill-card .sk-label { color: var(--lc, #fde68a); }
  .sk-badge { position: relative; width: 52px; height: 58px; flex-shrink: 0; clip-path: polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%); background: var(--lc); display: flex; align-items: center; justify-content: center; }
  .sk-badge::before { content: ""; position: absolute; inset: 3px; clip-path: inherit; background: #1e293b; }
  .skill-card .sk-badge img { position: relative; width: 30px; height: 30px; padding: 0; border: 0; background: none; border-radius: 0; }
  .sk-badge b { position: absolute; right: 9px; bottom: 9px; font: 900 12px/1 "Times New Roman", serif; color: var(--lc); }
  .sk-tag { display: inline-block; font-size: 12.5px; font-weight: bold; padding: 1px 8px; border-radius: 999px; margin-left: 6px; vertical-align: 1px; background: var(--lc); color: #0f172a; }
  .sk-tag.alt { background: #e2e8f0; }
  .sk-lvs { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
  .sk-lvs span { font-size: 13.5px; font-weight: bold; padding: 1px 8px; border-radius: 6px; border: 1.5px solid; background: rgba(15,23,42,0.7); }
  .sk-lvs span.on { color: #0f172a !important; }
  .off-duty { background: rgba(124,45,18,0.45); border: 1.5px solid #fb923c; border-radius: 8px; padding: 7px 12px; font-size: 14.5px; color: #ffedd5; }
  .off-duty b { color: #fdba74; }
  .b-off { background: #ea580c; color: #fff; font-size: 13.5px; font-weight: bold; padding: 4px 10px; }
  .hk-row { display: flex; align-items: center; gap: 14px; border: 1.5px solid #38bdf8; border-radius: 10px; padding: 8px 13px; background: rgba(12,74,110,0.28); cursor: pointer; transition: .15s; }
  .hk-row:hover { background: rgba(12,74,110,0.5); }
  .hk-row img { width: 64px; height: 64px; flex-shrink: 0; border-radius: 10px; }
  .hk-main { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 5px; }
  .hk-name { font-size: 16px; font-weight: bold; color: #f8fafc; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .hk-num { font-size: 13.5px; font-weight: normal; color: #e2e8f0; }
  .hk-name .elems { display: inline-flex; gap: 4px; }
  .hk-has { font-size: 14px; color: #f1f5f9; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .hk-has span { background: rgba(56,189,248,0.18); border: 1px solid #38bdf8; border-radius: 6px; padding: 0 7px; color: #e0f2fe; }
  .hk-more { font-size: 14px; color: #7dd3fc; font-weight: bold; white-space: nowrap; }
  .hk-empty { font-size: 14.5px; color: #fdba74; border: 1.5px dashed #fb923c; border-radius: 10px; padding: 10px 13px; }
  .home-grid-title { font-size: 20px; font-weight: bold; color: #f8fafc; margin: 4px 0 12px; }
  .home-rules { margin-top: 10px; display: flex; flex-direction: column; gap: 5px; background: rgba(15,23,42,0.6); border: 1.5px solid #38bdf8; border-radius: 10px; padding: 10px 14px; font-size: 15px; font-weight: normal; color: #f1f5f9; line-height: 1.6; }
  .home-rules b { color: #fde047; }
  .home-grid-title small { display: block; font-size: 14.5px; font-weight: normal; color: #e2e8f0; margin-top: 4px; }
  .home-kibo-wrap { padding-top: 10px; border-top: 1px dashed rgba(51,65,85,0.85); }
  .home-kibo-wrap .kibo .num { color: #e2e8f0; font-size: 12.5px; }
  /* 家園畢業總覽（網頁原生文字，任何 DPI 都清晰） */
  .hov { background: var(--card); border: 1px solid rgba(56,189,248,0.5); border-radius: 14px; padding: 20px 22px; margin-bottom: 18px; display: flex; flex-direction: column; gap: 18px; color: #f8fafc; font-size: 15px; line-height: 1.65; }
  .hov h2 { margin: 0; font-size: 22px; color: #f8fafc; }
  .hov h3 { margin: 0 0 10px; font-size: 18px; }
  .hov-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  .hov-sub { margin: 4px 0 0; font-size: 15px; color: #e2e8f0; }
  .hov-dl { font-size: 14px; white-space: nowrap; text-decoration: none; }
  .hov-flow { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); gap: 10px; }
  .hov-step { display: flex; align-items: center; gap: 10px; border: 1.5px solid; border-radius: 10px; padding: 9px 12px; background: rgba(15,23,42,0.55); }
  .hov-step img { width: 36px; height: 36px; flex-shrink: 0; }
  .hov-step b { display: block; font-size: 16px; }
  .hov-step span { font-size: 14px; color: #f1f5f9; }
  .hov-cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 16px; align-items: start; }
  .hov-box { border: 1.5px solid; border-radius: 12px; padding: 14px 16px; background: rgba(15,23,42,0.45); }
  .hov-note { margin: 0 0 12px; font-size: 14.5px; color: #f1f5f9; }
  .hov-bars { display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px; }
  .hov-bar { display: grid; grid-template-columns: 64px 1fr; align-items: center; gap: 10px; font-size: 15px; font-weight: bold; }
  .hov-bar .track { position: relative; height: 28px; }
  .hov-bar .fill { height: 100%; border-radius: 7px; display: flex; align-items: center; justify-content: flex-end; padding-right: 10px; font-size: 14.5px; font-weight: bold; color: #fff; white-space: nowrap; }
  .hov-ranch-kibos { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 10px 0 12px; }
  .hov-rk { text-align: center; border: 1.5px solid #f59e0b; border-radius: 10px; padding: 8px 4px; background: rgba(15,23,42,0.6); }
  .hov-rk img { width: 72px; height: 72px; display: block; margin: 0 auto 4px; border-radius: 8px; }
  .hov-rk b { display: block; font-size: 14.5px; }
  .hov-rk span { font-size: 13px; color: #fde68a; }
  .hov ul { margin: 0; padding-left: 20px; }
  .hov li { margin: 3px 0; font-size: 14.5px; }
  .hov li strong { color: #fde047; }
  .hov-sub2 { font-size: 15.5px; font-weight: bold; margin: 0 0 6px; }
  .hov-tiers { display: flex; flex-direction: column; gap: 7px; }
  .hov-tier { display: grid; grid-template-columns: 74px 1fr; gap: 10px; align-items: center; border: 1.5px solid; border-radius: 9px; padding: 7px 10px; background: rgba(15,23,42,0.6); font-size: 14.5px; }
  .hov-tier b { text-align: center; border-radius: 6px; padding: 3px 0; font-size: 14.5px; }
  @media (max-width: 540px) { .hov { padding: 14px 12px; } .hov h2 { font-size: 19px; } .hov-ranch-kibos { grid-template-columns: repeat(2, 1fr); } }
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
  /* Visual Equipment Set Infographic Card */
  .eq-vis-card { display: grid; grid-template-columns: 1fr 258px; gap: 14px; background: linear-gradient(180deg, rgba(22,30,49,0.96), rgba(15,23,42,0.98)); border: 1px solid rgba(148,163,184,0.28); border-radius: 16px; padding: 15px; margin-bottom: 16px; align-items: stretch; }
  @media (max-width: 960px) { .eq-vis-card { grid-template-columns: 1fr; } }
  .eq-vis-main { display: flex; flex-direction: column; gap: 11px; min-width: 0; }
  .eq-vis-stage { background: rgba(30,41,59,0.52); border: 1px solid rgba(148,163,184,0.18); border-radius: 12px; padding: 10px 11px; }
  .eq-vis-stage-head { display: flex; align-items: center; gap: 8px; margin-bottom: 9px; flex-wrap: wrap; }
  .eq-vis-tag-p { padding: 2px 9px; border-radius: 6px; font-size: 12.5px; font-weight: 800; background: rgba(139,92,246,0.34); color: #ddd6fe; border: 1px solid rgba(167,139,250,0.55); }
  .eq-vis-tag-g { padding: 2px 9px; border-radius: 6px; font-size: 12.5px; font-weight: 800; background: rgba(217,119,6,0.38); color: #fde047; border: 1px solid rgba(250,204,21,0.6); }
  .eq-vis-lv { font-size: 12.8px; font-weight: 800; color: #7dd3fc; }
  .eq-vis-items { display: flex; flex-wrap: wrap; gap: 8px; }
  .eq-vis-it { position: relative; width: 104px; display: flex; flex-direction: column; align-items: center; background: rgba(15,23,42,0.86); border: 1.5px solid #475569; border-radius: 11px; padding: 6px 5px 8px; cursor: pointer; transition: all .15s; text-align: center; }
  .eq-vis-it:hover { border-color: #38bdf8; transform: translateY(-2px); box-shadow: 0 4px 12px rgba(56,189,248,0.22); }
  .eq-vis-it.r-白 { border-color: rgba(148,163,184,0.45); }
  .eq-vis-it.r-綠 { border-color: rgba(74,222,128,0.5); }
  .eq-vis-it.r-藍 { border-color: rgba(96,165,250,0.55); }
  .eq-vis-it.r-紫 { border-color: rgba(167,139,250,0.58); }
  .eq-vis-it.r-金 { border-color: rgba(250,204,21,0.62); }
  .eq-vis-slot { font-size: 11px; color: #94a3b8; margin-bottom: 2px; }
  .eq-vis-it > img.eq-vis-img { width: 64px; height: 64px; object-fit: contain; display: block; margin: 2px auto 5px; }
  .eq-vis-elem { position: absolute; top: 5px; left: 5px; width: 19px; height: 19px; border-radius: 50%; margin: 0; }
  .eq-vis-nm { font-size: 12.5px; font-weight: 700; color: #f8fafc; line-height: 1.25; }
  .eq-vis-side { display: flex; flex-direction: column; justify-content: space-between; gap: 10px; background: rgba(15,23,42,0.66); border: 1px solid rgba(148,163,184,0.22); border-radius: 12px; padding: 13px 14px; }
  .eq-vis-title { font-size: 18px; font-weight: 900; color: #fde047; margin-bottom: 8px; display: flex; align-items: center; gap: 6px; }
  .eq-vis-eff { font-size: 13.2px; color: #e2e8f0; line-height: 1.55; margin-bottom: 7px; }
  .eq-vis-pill { display: inline-block; font-size: 11.5px; font-weight: 800; padding: 1px 7px; border-radius: 5px; margin-right: 6px; background: rgba(56,189,248,0.2); color: #bae6fd; border: 1px solid rgba(56,189,248,0.45); }
  .eq-vis-drop { padding-top: 9px; border-top: 1px dashed rgba(148,163,184,0.28); font-size: 12.8px; color: #cbd5e1; line-height: 1.5; }
  .eq-vis-drop b { color: #86efac; }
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
  /* Team Guides Tab */
  .tm-toolbar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; align-items: center; }
  .tm-toolbar .btn { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; }
  .tm-toolbar .btn img { width: 18px; height: 18px; border-radius: 50%; margin: 0; }
  .tm-lv-bar { display:flex; align-items:center; flex-wrap:wrap; gap:8px; margin:10px 0; padding:10px 14px; border-radius:12px; background:rgba(56,189,248,.08); border:1px solid rgba(56,189,248,.35); }
.tm-lv-lbl { font-weight:800; color:#7dd3fc; margin-right:4px; }
.tm-lv-desc { font-size:13.5px; color:#e2e8f0; margin-left:6px; }
.tm-lv-tag { margin-top:5px; font-size:12.5px; color:#fde68a; background:rgba(250,204,21,.1); border:1px solid rgba(250,204,21,.35); border-radius:8px; padding:2px 8px; display:inline-block; }
.tm-ver-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 12px; padding: 10px 14px; background: rgba(56,189,248,0.10); border: 1px solid rgba(56,189,248,0.35); border-radius: 12px; font-size: 14px; color: #e0f2fe; }
  .tm-ver-pill { display: inline-block; padding: 2px 10px; border-radius: 999px; background: #0284c7; color: #ffffff; font-weight: 800; font-size: 13px; margin-right: 6px; }
  .tm-counter-tag { display: inline-flex; align-items: center; gap: 5px; font-size: 13.5px; font-weight: 700; padding: 3px 10px; border-radius: 999px; background: rgba(34,197,94,0.16); color: #86efac; border: 1px solid rgba(74,222,128,0.4); }
  .tm-counter-tag img { width: 17px; height: 17px; border-radius: 50%; margin: 0; }
  .tm-sub-box { margin: 12px 0; background: rgba(15,23,42,0.62); border: 1px solid rgba(56,189,248,0.28); border-radius: 12px; overflow: hidden; }
  .tm-sub-title { padding: 8px 12px; background: rgba(30,41,59,0.85); color: #bae6fd; font-size: 14.5px; font-weight: 800; border-bottom: 1px solid rgba(148,163,184,0.16); }
  .tm-sub-tbl { width: 100%; border-collapse: collapse; font-size: 14.2px; color: #f8fafc; }
  .tm-sub-tbl th, .tm-sub-tbl td { padding: 8px 11px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: left; vertical-align: top; }
  .tm-sub-tbl th { color: #e2e8f0; font-size: 13.5px; background: rgba(15,23,42,0.55); white-space: nowrap; }
  .tm-sub-tbl tr:last-child td { border-bottom: none; }
  .tm-legend { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 16px; padding: 10px 14px; background: rgba(15,23,42,0.72); border: 1px solid rgba(148,163,184,0.22); border-radius: 12px; font-size: 14.5px; color: #f1f5f9; }
  .tm-card { background: linear-gradient(180deg, rgba(22,30,49,0.95), rgba(15,23,42,0.96)); border: 1px solid rgba(148,163,184,0.24); border-radius: 16px; padding: 18px; margin-bottom: 20px; box-shadow: 0 8px 24px rgba(0,0,0,0.28); }
  .tm-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 8px; }
  .tm-title-wrap { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .tm-title { font-size: 21px; font-weight: 800; color: #ffffff; }
  .tm-badge { font-size: 13.5px; font-weight: 700; padding: 3px 11px; border-radius: 999px; background: linear-gradient(135deg, rgba(217,119,6,0.9), rgba(234,179,8,0.9)); color: #0f172a; }
  .tm-badge.sr4 { background: rgba(139,92,246,0.34); color: #ede9fe; border: 1px solid rgba(167,139,250,0.6); }
  .tm-model { font-size: 13.5px; font-weight: 700; padding: 3px 11px; border-radius: 999px; background: rgba(56,189,248,0.18); color: #bae6fd; border: 1px solid rgba(56,189,248,0.45); }
  .tm-summary { font-size: 15.5px; font-weight: 500; text-shadow: 0 0 0.45px rgba(248,250,252,0.5); color: #f8fafc; line-height: 1.65; margin-bottom: 12px; letter-spacing: 0.15px; }
  .tm-pc-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }
  @media (max-width: 780px) { .tm-pc-grid { grid-template-columns: 1fr; } }
  .tm-pc-box { border-radius: 10px; padding: 9px 12px; font-size: 14px; line-height: 1.6; }
  .tm-pc-box.pros { background: rgba(22,163,74,0.12); border: 1px solid rgba(74,222,128,0.35); color: #dcfce7; }
  .tm-pc-box.cons { background: rgba(244,63,94,0.11); border: 1px solid rgba(251,113,133,0.36); color: #ffe4e6; }
  .tm-pc-lbl { font-weight: 800; font-size: 13.5px; margin-bottom: 3px; }
  .tm-pc-box.pros .tm-pc-lbl { color: #86efac; }
  .tm-pc-box.cons .tm-pc-lbl { color: #fda4af; }
  .tm-rank-box { background: rgba(15,23,42,0.78); border: 1px solid rgba(250,204,21,0.35); border-radius: 14px; padding: 14px 16px; margin-bottom: 16px; }
  .tm-rank-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
  .tm-rank-title { font-size: 16.5px; font-weight: 800; color: #fde047; }
  .tm-rank-note { font-size: 12.8px; color: #cbd5e1; }
  .tm-rank-tbl { width: 100%; border-collapse: collapse; font-size: 13.8px; color: #f8fafc; }
  .tm-rank-tbl th, .tm-rank-tbl td { padding: 7px 10px; border-bottom: 1px solid rgba(148,163,184,0.14); text-align: left; vertical-align: middle; }
  .tm-rank-tbl th { color: #94a3b8; font-size: 12.5px; font-weight: 700; background: rgba(30,41,59,0.65); white-space: nowrap; }
  .tm-rank-tbl tbody tr { cursor: pointer; transition: background .15s; }
  .tm-rank-tbl tbody tr:hover { background: rgba(56,189,248,0.12); }
  .tm-rank-tbl tr:last-child td { border-bottom: none; }
  .tm-rank-num { display: inline-flex; align-items: center; justify-content: center; width: 26px; height: 26px; border-radius: 8px; font-weight: 900; font-size: 13px; background: rgba(51,65,85,0.85); color: #e2e8f0; }
  .tm-rank-num.r1 { background: linear-gradient(135deg, #d97706, #facc15); color: #0f172a; }
  .tm-rank-num.r2 { background: linear-gradient(135deg, #64748b, #cbd5e1); color: #0f172a; }
  .tm-rank-num.r3 { background: linear-gradient(135deg, #9a3412, #fb923c); color: #ffffff; }
  .tm-bar-wrap { display: flex; align-items: center; gap: 8px; min-width: 150px; }
  .tm-bar-bg { flex: 1; height: 8px; background: rgba(51,65,85,0.7); border-radius: 999px; overflow: hidden; }
  .tm-bar-fill { height: 100%; background: linear-gradient(90deg, #38bdf8, #facc15); border-radius: 999px; }
  .tm-bar-val { font-weight: 800; color: #7dd3fc; font-size: 13px; min-width: 42px; text-align: right; }
  .tm-rank-pill { display: inline-flex; align-items: center; gap: 4px; padding: 3px 10px; border-radius: 999px; font-size: 13px; font-weight: 800; background: rgba(250,204,21,0.18); color: #fef08a; border: 1px solid rgba(250,204,21,0.48); }
  .tm-roster-bar { background: rgba(30,41,59,0.68); border: 1px solid rgba(56,189,248,0.34); border-radius: 12px; padding: 10px 13px; margin-bottom: 12px; display: flex; flex-direction: column; gap: 8px; }
  .tm-roster-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
  .tm-roster-cur { font-size: 13.8px; font-weight: 800; color: #e0f2fe; }
  .tm-roster-cur b { color: #fde047; }
  .tm-reset-btn { padding: 3px 10px; border-radius: 999px; border: 1px solid rgba(148,163,184,0.45); background: rgba(15,23,42,0.75); color: #cbd5e1; font-size: 12px; font-weight: 700; cursor: pointer; }
  .tm-reset-btn:hover { border-color: #7dd3fc; color: #ffffff; }
  .tm-roster-rows { display: flex; flex-direction: column; gap: 7px; }
  .tm-roster-row { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; }
  .tm-roster-slot { font-size: 12.8px; font-weight: 800; color: #7dd3fc; min-width: 92px; }
  .tm-alt-bar { background: rgba(56,189,248,0.10); border: 1px solid rgba(56,189,248,0.32); border-radius: 10px; padding: 7px 9px; margin-bottom: 2px; }
  .tm-alt-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-bottom: 6px; flex-wrap: wrap; }
  .tm-alt-lbl { font-size: 12.2px; font-weight: 800; color: #7dd3fc; }
  .tm-cmp-btn { padding: 2px 9px; border-radius: 999px; border: 1px solid rgba(250,204,21,0.65); background: rgba(250,204,21,0.16); color: #fef08a; font-size: 12px; font-weight: 800; cursor: pointer; transition: all .15s; white-space: nowrap; }
  .tm-cmp-btn:hover { background: rgba(250,204,21,0.32); color: #ffffff; transform: translateY(-1px); }
  .modal-box.cmp-modal { max-width: 1140px; width: 96vw; padding: 20px 22px; }
  .cmp-head { margin-bottom: 12px; padding-right: 36px; }
  .cmp-title { font-size: 19px; font-weight: 800; color: #ffffff; margin-bottom: 4px; }
  .cmp-sub { font-size: 13.5px; color: #cbd5e1; }
  .cmp-chips { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 14px; }
  .cmp-chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 11px 4px 5px; border-radius: 999px; border: 1px solid rgba(148,163,184,0.38); background: rgba(15,23,42,0.75); color: #94a3b8; font-size: 13px; font-weight: 700; cursor: pointer; transition: all .15s; }
  .cmp-chip img { width: 22px; height: 22px; border-radius: 50%; object-fit: cover; object-position: center 15%; }
  .cmp-chip.on { background: rgba(2,132,199,0.38); border-color: #7dd3fc; color: #ffffff; }
  .cmp-scroll { overflow-x: auto; border: 1px solid rgba(148,163,184,0.24); border-radius: 12px; background: rgba(15,23,42,0.75); }
  .cmp-tbl { width: 100%; border-collapse: collapse; font-size: 13.8px; color: #f8fafc; min-width: 640px; }
  .cmp-tbl th, .cmp-tbl td { padding: 10px 12px; border-bottom: 1px solid rgba(148,163,184,0.16); border-right: 1px solid rgba(148,163,184,0.12); vertical-align: top; text-align: left; }
  .cmp-tbl th:last-child, .cmp-tbl td:last-child { border-right: none; }
  .cmp-tbl tr:last-child td, .cmp-tbl tr:last-child th { border-bottom: none; }
  .cmp-tbl .cmp-row-lbl { width: 118px; min-width: 106px; background: rgba(30,41,59,0.92); color: #bae6fd; font-weight: 800; font-size: 13.2px; position: sticky; left: 0; z-index: 2; white-space: nowrap; }
  .cmp-col-head { background: rgba(30,41,59,0.72); min-width: 215px; }
  .cmp-col-head.cur { background: linear-gradient(180deg, rgba(2,132,199,0.28), rgba(30,41,59,0.85)); }
  .cmp-char-top { display: flex; align-items: center; gap: 9px; margin-bottom: 6px; }
  .cmp-char-name { font-size: 16.5px; font-weight: 800; color: #ffffff; display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
  .cmp-char-name img { width: 17px; height: 17px; border-radius: 50%; margin: 0; }
  .cmp-apply-btn { width: 100%; margin-top: 8px; padding: 6px 10px; border-radius: 8px; border: 1px solid rgba(56,189,248,0.6); background: rgba(2,132,199,0.32); color: #e0f2fe; font-size: 13px; font-weight: 800; cursor: pointer; transition: all .15s; }
  .cmp-apply-btn:hover { background: #0284c7; color: #ffffff; }
  .cmp-apply-btn.active { background: rgba(34,197,94,0.24); border-color: rgba(74,222,128,0.65); color: #86efac; cursor: default; }
  .cmp-verdict { color: #fef08a; font-weight: 600; line-height: 1.55; }
  .cmp-tbl ul { margin: 0; padding-left: 16px; }
  .cmp-tbl li { margin: 3px 0; line-height: 1.5; }
  .tm-alt-pills { display: flex; flex-wrap: wrap; gap: 6px; }
  .tm-alt-pill { display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px 3px 4px; border-radius: 999px; border: 1px solid rgba(148,163,184,0.35); background: rgba(15,23,42,0.85); color: #e2e8f0; font-size: 12.8px; font-weight: 700; cursor: pointer; transition: all .15s; }
  .tm-alt-pill:hover { border-color: #7dd3fc; color: #ffffff; transform: translateY(-1px); }
  .tm-alt-pill.active { background: linear-gradient(135deg, rgba(2,132,199,0.85), rgba(56,189,248,0.75)); border-color: #bae6fd; color: #ffffff; box-shadow: 0 0 10px rgba(56,189,248,0.45); }
  .tm-alt-pill img { width: 22px; height: 22px; border-radius: 50%; object-fit: cover; object-position: center 15%; background: #1e293b; border: 1px solid rgba(255,255,255,0.35); }
  .tm-alt-tag { font-size: 11px; font-weight: 700; padding: 1px 5px; border-radius: 4px; background: rgba(15,23,42,0.55); color: #fde047; }
  .tm-alt-pill.active .tm-alt-tag { background: rgba(15,23,42,0.4); color: #fef08a; }
  .tm-flow { display: grid; grid-template-columns: 1fr 28px 1fr 28px 1fr; gap: 10px; align-items: stretch; margin-bottom: 16px; }
  @media (max-width: 960px) { .tm-flow { grid-template-columns: 1fr; } .tm-arrow { transform: rotate(90deg); height: 22px; } }
  .tm-arrow { display: flex; align-items: center; justify-content: center; color: #38bdf8; font-size: 22px; font-weight: 900; text-shadow: 0 0 12px rgba(56,189,248,0.55); }
  .tm-node { background: rgba(15,23,42,0.82); border: 1px solid rgba(148,163,184,0.26); border-radius: 14px; padding: 13px; display: flex; flex-direction: column; gap: 10px; }
  .tm-node.dps { border-color: rgba(250,204,21,0.58); background: linear-gradient(180deg, rgba(45,35,18,0.45), rgba(15,23,42,0.9)); }
  .tm-node.sub { border-color: rgba(244,63,94,0.48); background: linear-gradient(180deg, rgba(45,20,30,0.4), rgba(15,23,42,0.9)); }
  .tm-node-top { display: flex; align-items: center; gap: 11px; }
  .tm-ava-wrap { width: 66px; height: 66px; border-radius: 13px; overflow: hidden; flex-shrink: 0; border: 2px solid #94a3b8; background: radial-gradient(circle at 50% 35%, #1e293b, #0b1120); display: flex; align-items: center; justify-content: center; }
  .tm-ava-wrap.r5 { border-color: #facc15; box-shadow: 0 0 10px rgba(250,204,21,0.32); }
  .tm-ava-wrap.r4 { border-color: #a78bfa; box-shadow: 0 0 8px rgba(167,139,250,0.3); }
  .tm-ava { width: 100%; height: 100%; object-fit: cover; object-position: center 15%; image-rendering: -webkit-optimize-contrast; filter: contrast(1.06) saturate(1.04); }
  .tm-ava.zoom { transform: scale(1.16); transform-origin: center 22%; }
  .tm-ava-placeholder { width: 58px; height: 58px; border-radius: 12px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; font-size: 26px; color: #bae6fd; background: radial-gradient(circle at 30% 30%, #38bdf8, #1e293b); border: 2px solid #7dd3fc; }
  .tm-node-info { min-width: 0; flex: 1; }
  .tm-node-name { font-size: 18px; font-weight: 800; color: #ffffff; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .tm-node-alt { font-size: 13px; color: #e2e8f0; font-weight: 500; }
  .tm-role-tag { display: inline-block; font-size: 13px; font-weight: 700; padding: 2px 9px; border-radius: 999px; margin-top: 4px; }
  .tm-role-tag.dps { background: rgba(250,204,21,0.24); color: #fef08a; border: 1px solid rgba(250,204,21,0.5); }
  .tm-role-tag.sub { background: rgba(244,63,94,0.22); color: #fecdd3; border: 1px solid rgba(244,63,94,0.5); }
  .tm-role-tag.sup { background: rgba(56,189,248,0.2); color: #bae6fd; border: 1px solid rgba(56,189,248,0.45); }
  .tm-node-elems { display: inline-flex; gap: 3px; align-items: center; }
  .tm-node-elems img { width: 19px; height: 19px; border-radius: 50%; margin: 0; }
  .tm-src-box { background: rgba(30,41,59,0.65); border: 1px solid rgba(148,163,184,0.18); border-radius: 10px; padding: 8px 10px; font-size: 14.2px; line-height: 1.6; color: #f8fafc; }
  .tm-src-lbl { font-size: 13px; font-weight: 700; color: #e2e8f0; margin-bottom: 4px; display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .tm-src-lbl .tm-link { color: #7dd3fc; cursor: pointer; text-decoration: underline; text-underline-offset: 2px; font-size: 13.5px; }
  .tm-src-lbl .tm-link:hover { color: #e0f2fe; }
  .tm-src-box ul { margin: 0; padding-left: 16px; }
  .tm-src-box li { margin: 3px 0; }
  .tg { display: inline-block; font-size: 12px; font-weight: 800; padding: 0 6px; border-radius: 4px; margin-right: 5px; vertical-align: 1px; }
  .tg-team { background: rgba(250,204,21,0.24); color: #fef08a; border: 1px solid rgba(250,204,21,0.55); }
  .tg-partner { background: rgba(56,189,248,0.24); color: #bae6fd; border: 1px solid rgba(56,189,248,0.55); }
  .tg-self { background: rgba(167,139,250,0.26); color: #ede9fe; border: 1px solid rgba(167,139,250,0.55); }
  .tg-enemy { background: rgba(244,63,94,0.24); color: #fecdd3; border: 1px solid rgba(244,63,94,0.55); }
  .tm-build-tbl { width: 100%; border-collapse: collapse; font-size: 14.8px; color: #f8fafc; margin-bottom: 12px; background: rgba(15,23,42,0.62); border-radius: 10px; overflow: hidden; }
  .tm-build-tbl th, .tm-build-tbl td { padding: 9px 11px; border-bottom: 1px solid rgba(148,163,184,0.16); text-align: left; vertical-align: top; }
  .tm-build-tbl th { background: rgba(30,41,59,0.85); color: #e2e8f0; font-size: 14px; font-weight: 700; white-space: nowrap; }
  .tm-build-tbl tr:last-child td { border-bottom: none; }
  .tm-click { color: #7dd3fc; font-weight: 700; cursor: pointer; border-bottom: 1px dashed rgba(125,211,252,0.65); }
  .tm-click:hover { color: #fde047; border-bottom-color: #fde047; }
  .tm-subs { font-size: 14.5px; color: #f1f5f9; background: rgba(30,41,59,0.65); border-left: 3px solid #38bdf8; padding: 9px 13px; border-radius: 6px; margin-bottom: 12px; line-height: 1.6; }
  .tm-step-tbl { width: 100%; border-collapse: collapse; font-size: 14.2px; color: #f8fafc; }
  .tm-step-tbl th, .tm-step-tbl td { padding: 8px 10px; border-bottom: 1px solid rgba(148,163,184,0.15); text-align: left; vertical-align: top; }
  .tm-step-tbl th { background: rgba(15,23,42,0.88); color: #e2e8f0; font-size: 13.5px; white-space: nowrap; }
  .home-banner { width: 100%; max-width: none; margin: 0 auto 18px; background: var(--card); border: 1px solid rgba(56,189,248,0.45); border-radius: 14px; padding: 16px 18px; display: flex; flex-direction: column; gap: 12px; box-sizing: border-box; }
  .home-banner-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .home-banner-head h2 { margin: 0; font-size: 18px; color: #f8fafc; }
  .home-banner-img { width: 100%; max-width: 100%; height: auto; border-radius: 10px; border: 1px solid rgba(71,85,105,0.8); display: block; cursor: zoom-in; }
  .to-top { position: fixed; right: 18px; bottom: 28px; width: 46px; height: 46px; border-radius: 50%; border: 1px solid rgba(56,189,248,0.55); background: rgba(30,41,59,0.55); color: #e0f2fe; font-size: 20px; line-height: 1; cursor: pointer; z-index: 50; backdrop-filter: blur(4px); box-shadow: 0 4px 14px rgba(0,0,0,0.35); opacity: 0; visibility: hidden; transform: translateY(8px); transition: opacity .2s, transform .2s, visibility .2s, background .15s; }
  .to-top.show { opacity: 1; visibility: visible; transform: none; }
  .to-top:hover { background: rgba(56,189,248,0.35); }
  @media (max-width: 600px) { .to-top { right: 12px; bottom: 18px; width: 42px; height: 42px; } }
</style>
</head>
<body>
<div class="wrap">
  <h1>《藍色星原：旅謠》圖鑑與養成攻略</h1>

  <div class="main-tabs">
    <button class="main-tab active" data-section="pokedex">📖 奇波圖鑑</button>
    <button class="main-tab" data-section="teams">👥 角色配隊</button>
    <button class="main-tab" data-section="equip">⚔️ 裝備圖鑑</button>
    <button class="main-tab" data-section="home">🏡 家園放置推薦</button>
    <a class="main-tab-link" href="map/">🗺️ 互動地圖</a>
    <button class="main-tab" data-section="elem">⚡ 屬性相剋</button>
  </div>

  <div class="rare-wrap" id="rareWrap">
    <div class="rare-bar">
      <span class="rare-bar-title">📌 稀有奇波取得方式速查</span>
      <button class="rare-toggle" id="rareToggle">收合速查 ▲</button>
    </div>
    <div class="rare-grid" id="rareGrid">
    <div class="rare-box">
      <h3>💖 角色好感度贈送（野外抓不到）</h3>
      <p>芃芃、米蒂、法蘭塔、卡塔露、米砂、紅寶石、蘭香子、艾妮絲、諾諾、源千代、夏兒、末音、莉莉、楓糖（共 14 位角色牽絆 6 級領取專屬奇波）</p>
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
    </div>
    <div class="stats" id="stats"></div>
    <div id="pokedexElemFilters" style="display:flex;flex-wrap:wrap;gap:6px;width:100%;margin-top:2px;align-items:center;"></div>
  </div>

  <div class="chain-list" id="list"></div>
</div>

<div class="modal-mask hidden" id="kiboModal">
  <div class="modal-box" id="kiboModalBox"></div>
</div>
<button class="to-top" id="toTop" type="button" title="回到頂端" aria-label="回到頂端">▲</button>

<script>
const CHAINS = __DATA__;
const EXTRA = __EXTRA__;
const ELEM_ICONS = __ELEM_ICONS__;
const HOME_GUIDE = __HOME_GUIDE__;
const KIBO_SKILLS = __KIBO_SKILLS__;
const EQUIPMENT = __EQUIPMENT__;
// 最高同調星數：取 maxStar、starSteps 與詞條解鎖星數的最大值，之後出現更高星的配置也能完整顯示
(function () {
  const all = [];
  (EQUIPMENT.sets || []).forEach(s => (s.items || []).forEach(it => all.push(it)));
  (EQUIPMENT.loose || []).forEach(it => { if (it && typeof it === "object") all.push(it); });
  all.forEach(it => {
    let m = it.maxStar || 0;
    (it.starSteps || []).forEach(s => { if (s > m) m = s; });
    (it.entries || []).forEach(en => (en.steps || []).forEach(st => { if (st.star > m) m = st.star; }));
    it.maxStar = m;
  });
})();
const TEAM_GUIDES = __TEAM_GUIDES__;
let teamFilter = "all";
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

  const makeVisItem = (it, setObj) => {
    const div = document.createElement("div");
    div.className = "eq-vis-it r-" + it.rarity;
    const elemBadge = it.elem && ELEM_ICONS[it.elem]
      ? `<img class="eq-vis-elem" src="${ELEM_ICONS[it.elem]}" alt="${it.elem}" title="${it.elem}屬性" />`
      : "";
    div.innerHTML = `
      ${elemBadge}
      <div class="eq-vis-slot">${it.slot}</div>
      <img class="eq-vis-img" src="${it.img}" alt="${it.name}" loading="lazy" />
      <div class="eq-vis-nm">${it.name}</div>
    `;
    div.onclick = () => openEquipModal(it, setObj);
    return div;
  };

  const elemOrd = { "火": 0, "水": 1, "冰": 2, "雷": 3, "木": 4, "風": 5, "地": 6, "光": 7, "暗": 8, "無": 9 };
  const topWeapons = EQUIPMENT.loose
    .filter(it => it.slot === "武器" && (it.rarity === "金" || it.rarity === "紫") && matchR(it))
    .sort((a, b) => (a.rarity === b.rarity ? 0 : (a.rarity === "金" ? -1 : 1)) || ((elemOrd[a.elem] ?? 99) - (elemOrd[b.elem] ?? 99)));
  if (topWeapons.length) {
    const wCard = document.createElement("div");
    wCard.className = "eq-set-card";
    wCard.innerHTML = `
      <div class="eq-set-head">
        <span class="eq-set-title">⚔️ 功能性武器散件</span>
      </div>
      <div class="eq-vis-items"></div>
    `;
    const wGrid = wCard.querySelector(".eq-vis-items");
    topWeapons.forEach(it => wGrid.appendChild(makeVisItem(it, null)));
    list.appendChild(wCard);
  }

  const slotOrd = { "上裝": 0, "下裝": 1, "頭飾": 2, "手飾": 3, "武器": 4 };
  const sortSlot = (a, b) => {
    const aAcc = (a.slot === "頭飾" || a.slot === "手飾") ? 1 : 0;
    const bAcc = (b.slot === "頭飾" || b.slot === "手飾") ? 1 : 0;
    if (aAcc !== bAcc) return aAcc - bAcc;
    if (aAcc === 1) {
      const ea = elemOrd[a.elem] ?? 99, eb = elemOrd[b.elem] ?? 99;
      if (ea !== eb) return ea - eb;
    }
    return (slotOrd[a.slot] ?? 9) - (slotOrd[b.slot] ?? 9);
  };

  EQUIPMENT.sets.forEach(s => {
    const items = s.items.filter(matchR);
    if (!items.length) return;
    const purples = items.filter(it => it.rarity === "紫").sort(sortSlot);
    const golds = items.filter(it => it.rarity === "金").sort(sortSlot);
    const others = items.filter(it => it.rarity !== "紫" && it.rarity !== "金").sort(sortSlot);

    const dropSet = new Set();
    s.items.forEach(it => {
      if (it.rarity === "金") (it.ways || []).forEach(w => {
        if (w.startsWith("委託-")) dropSet.add(w.replace(/^委託-/, "").replace(/[ⅠⅡⅢⅣⅤ]+$/, ""));
      });
    });
    const drops = [...dropSet].slice(0, 3).join(" ／ ");

    const card = document.createElement("div");
    card.className = "eq-vis-card";

    const main = document.createElement("div");
    main.className = "eq-vis-main";
    const addStage = (tagCls, tagTxt, lvTxt, arr) => {
      if (!arr.length) return;
      const st = document.createElement("div");
      st.className = "eq-vis-stage";
      st.innerHTML = `<div class="eq-vis-stage-head"><span class="${tagCls}">${tagTxt}</span><span class="eq-vis-lv">${lvTxt}</span></div><div class="eq-vis-items"></div>`;
      const row = st.querySelector(".eq-vis-items");
      arr.forEach(it => row.appendChild(makeVisItem(it, s)));
      main.appendChild(st);
    };
    addStage("eq-vis-tag-g", "金裝", "Lv.45", golds);
    addStage("eq-vis-tag-p", "紫裝", "Lv.30", purples);
    if (others.length) addStage("eq-vis-tag-p", "其他品階", "", others);

    const side = document.createElement("div");
    side.className = "eq-vis-side";
    side.innerHTML = `
      <div>
        <div class="eq-vis-title">🧩 ${s.name}</div>
        ${(s.bonuses || []).map(b => `<div class="eq-vis-eff"><span class="eq-vis-pill">${b.count} 件</span>${formatSkillDesc(b.desc)}</div>`).join("")}
      </div>
      ${drops ? `<div class="eq-vis-drop">📍 主要掉落副本：<br><b>${drops}</b></div>` : ""}
    `;
    card.appendChild(main);
    card.appendChild(side);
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
      <div class="eq-vis-items"></div>
    `;
    const grid = card.querySelector(".eq-vis-items");
    loose.forEach(it => grid.appendChild(makeVisItem(it, null)));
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

let teamNodeSel = {};

function fmtTeamLine(txt) {
  if (!txt) return "";
  let s = txt;
  // Detect target scope badge at front so user sees at a glance: 全隊 / 搭檔 / 自身 / 敵方
  let badge = "";
  if (/^不依賴|^吃滿/.test(s)) {
    badge = '<span class="tg tg-self">自身</span>';
  } else if (/^趁勝追擊/.test(s)) {
    badge = '<span class="tg tg-team">全隊</span>';
  } else if (/敵方|掛「|使敵方|被破韌|易傷/.test(s)) {
    badge = '<span class="tg tg-enemy">敵方</span>';
  } else if (/搭檔/.test(s)) {
    badge = '<span class="tg tg-partner">搭檔</span>';
  } else if (/^產 \+|全隊|友方|主控|切人可繼承|治療後受治療|隊伍|離場/.test(s)) {
    badge = '<span class="tg tg-team">全隊</span>';
  } else if (/自身|入場|暴擊|超限強度 \+120|消印記|大招|星鳴|不消耗|不依賴/.test(s)) {
    badge = '<span class="tg tg-self">自身</span>';
  }
  s = s.replace(/([+-]?\d+(?:\.\d+)?%?(?:~\d+(?:\.\d+)?%)?(?:×\d+)?)/g, '<span class="hl-num">$1</span>');
  return badge + s;
}

function findEquipByName(name) {
  if (!name) return null;
  for (const it of (EQUIPMENT.loose || [])) {
    if (it.name === name) return { it, setObj: null };
  }
  for (const s of (EQUIPMENT.sets || [])) {
    for (const it of (s.items || [])) {
      if (it.name === name) return { it, setObj: s };
    }
  }
  return null;
}

function openAltCompareModal(teamObj, nodeIdx) {
  const baseNd = teamObj.nodes[nodeIdx];
  const alts = baseNd.alts || [];
  if (!alts.length) return;
  const candidates = [Object.assign({ _altIdx: -1, tag: "推薦預設" }, baseNd)].concat(
    alts.map((a, i) => Object.assign({ _altIdx: i }, a))
  );
  const selKey = teamObj.id + "_" + nodeIdx;
  const activeAltIdx = (selKey in teamNodeSel) ? teamNodeSel[selKey] : -1;
  let picked = new Set(candidates.map(c => c._altIdx));

  const mask = document.createElement("div");
  mask.className = "modal-mask";
  mask.onclick = e => { if (e.target === mask) mask.remove(); };

  const box = document.createElement("div");
  box.className = "modal-box cmp-modal";

  function draw() {
    const cols = candidates.filter(c => picked.has(c._altIdx));
    const chipsHtml = candidates.map(c => {
      const on = picked.has(c._altIdx);
      return `<button class="cmp-chip${on ? " on" : ""}" data-pick="${c._altIdx}">
        ${c.img ? `<img src="${c.img}" alt="${c.name}" referrerpolicy="no-referrer" />` : ""}
        <span>${c.name}</span>
        <span class="tm-alt-tag">${c.tag || ""}</span>
      </button>`;
    }).join("");

    const headCols = cols.map(c => {
      const isCur = c._altIdx === activeAltIdx;
      const isSb = c.name === "星臨者";
      const elems = (c.elems || []).map(el => ELEM_ICONS[el] ? `<img src="${ELEM_ICONS[el]}" alt="${el}" />` : "").join("");
      return `<th class="cmp-col-head${isCur ? " cur" : ""}">
        <div class="cmp-char-top">
          <div class="tm-ava-wrap r${c.rarity}" style="width:48px;height:48px;">
            <img class="tm-ava${isSb ? "" : " zoom"}" src="${c.img}" alt="${c.name}" referrerpolicy="no-referrer" />
          </div>
          <div>
            <div class="cmp-char-name"><span>${c.name}</span>${elems}</div>
            <div style="font-size:12px;color:#cbd5e1;margin-top:2px;">${c.rarity}★ · ${c.role}</div>
          </div>
        </div>
        <span class="tm-alt-tag">${c.tag || ""}</span>
      </th>`;
    }).join("");

    const row = (lbl, fn) => `<tr><th class="cmp-row-lbl">${lbl}</th>${cols.map(c => `<td>${fn(c)}</td>`).join("")}</tr>`;
    const bodyHtml = [
      row("💥 傷害／增傷", c => fmtTeamLine((c.cmp && c.cmp.dmg) || "—")),
      row("✨ 印記產出", c => fmtTeamLine((c.cmp && c.cmp.marks) || "—")),
      row("🛡️ 地圖難度 3「躍之星湧」 生存", c => (c.cmp && c.cmp.surv) || "—"),
      row("💰 造價／操作", c => (c.cmp && c.cmp.cost) || "—"),
      row("👤 核心技能", c => `<ul>${(c.skillBuffs || []).map(l => `<li>${fmtTeamLine(l)}</li>`).join("")}</ul>`),
      row("🧩 推薦套裝", c => `<div style="font-weight:700;color:#bae6fd;margin-bottom:3px;">${c.setName} 4件</div><div>${fmtTeamLine(c.setBuff)}</div>`),
      row("🐾 搭配奇波", c => `<div style="font-weight:700;color:#7dd3fc;margin-bottom:3px;">${c.kiboName}</div><div>${fmtTeamLine(c.kiboBuff)}</div>`),
      row("🎯 選用建議", c => {
        const isCur = c._altIdx === activeAltIdx;
        return `<div class="cmp-verdict">${(c.cmp && c.cmp.verdict) || ""}</div>
          <button class="cmp-apply-btn${isCur ? " active" : ""}" data-apply="${c._altIdx}">${isCur ? "✓ 目前顯示中" : "套用此角色到卡片"}</button>`;
      })
    ].join("");

    box.innerHTML = `
      <button class="modal-close" title="關閉">×</button>
      <div class="cmp-head">
        <div class="cmp-title">⚖️ ${teamObj.title} — 替代角色並排比較（共 ${candidates.length} 位）</div>
        <div class="cmp-sub">點選下方角色標籤可自由勾選要並排比較的對象（適合 4～5 位候選時聚焦對比），或直接點擊「套用此角色」切換主卡片。</div>
      </div>
      <div class="cmp-chips">${chipsHtml}</div>
      <div class="cmp-scroll">
        <table class="cmp-tbl">
          <thead><tr><th class="cmp-row-lbl">比較項目</th>${headCols}</tr></thead>
          <tbody>${bodyHtml}</tbody>
        </table>
      </div>
    `;
    box.querySelector(".modal-close").onclick = () => mask.remove();
    box.querySelectorAll("[data-pick]").forEach(btn => {
      btn.onclick = () => {
        const id = parseInt(btn.dataset.pick, 10);
        if (picked.has(id)) {
          if (picked.size > 1) picked.delete(id);
        } else {
          picked.add(id);
        }
        draw();
      };
    });
    box.querySelectorAll("[data-apply]").forEach(btn => {
      btn.onclick = () => {
        const id = parseInt(btn.dataset.apply, 10);
        teamNodeSel[selKey] = id;
        mask.remove();
        render();
      };
    });
  }

  draw();
  mask.appendChild(box);
  document.body.appendChild(mask);
}

// ===== 整組陣容切換（每個陣容都有獨立、已核對的資料）=====
let teamVariantSel = {};
let teamHeroLv = 80;
const TEAM_LV_INFO = { 60: "星識 30 以上｜臨階 V", 70: "星識 40 以上｜臨階 VI", 80: "星識 50 以上｜臨階 VII" };
function tvLv(v) { return (v && v.byLv && v.byLv[teamHeroLv]) ? Object.assign({}, v, v.byLv[teamHeroLv]) : v; }

function tmNodeHtml(nd) {
  const isStarborne = nd.name === "星臨者";
  const ava = nd.img
    ? `<div class="tm-ava-wrap r${nd.rarity}"><img class="tm-ava${isStarborne ? "" : " zoom"}" src="${nd.img}" alt="${nd.name}" loading="lazy" referrerpolicy="no-referrer" /></div>`
    : `<div class="tm-ava-placeholder">✦</div>`;
  const elemsHtml = (nd.elems || []).map(el => ELEM_ICONS[el] ? `<img src="${ELEM_ICONS[el]}" alt="${el}" title="${el}" />` : "").join("");
  const roleIcon = nd.roleType === "dps" ? "👑 " : (nd.roleType === "sub" ? "⚔️ " : "✨ ");
  const skLis = (nd.skillBuffs || []).map(line => `<li>${fmtTeamLine(line)}</li>`).join("");
  return `
    <div class="tm-node ${nd.roleType}">
      <div class="tm-node-top">
        ${ava}
        <div class="tm-node-info">
          <div class="tm-node-name"><span>${nd.name}</span><span class="tm-node-elems">${elemsHtml}</span></div>
          <span class="tm-role-tag ${nd.roleType}">${roleIcon}${nd.role}</span>
          ${nd.lvTag ? `<div class="tm-lv-tag">${nd.lvTag}</div>` : ""}
        </div>
      </div>
      <div class="tm-src-box">
        <div class="tm-src-lbl"><span>👤 角色技能（誰提供／消耗）</span></div>
        <ul>${skLis}</ul>
      </div>
      <div class="tm-src-box">
        <div class="tm-src-lbl"><span>🛡️ 套裝：${nd.setName}</span></div>
        <div>${fmtTeamLine(nd.setBuff)}</div>
      </div>
      <div class="tm-src-box">
        <div class="tm-src-lbl"><span>🐾 搭配奇波</span><span class="tm-link" data-open-kibo="${nd.kiboName}">${nd.kiboName} ↗</span></div>
        <div>${fmtTeamLine(nd.kiboBuff)}</div>
        ${nd.kiboAltName ? `<div style="margin-top:6px;padding-top:6px;border-top:1px dashed rgba(148,163,184,0.28);"><div class="tm-src-lbl" style="margin-bottom:2px;"><span style="color:#fde68a;">🔄 奇波平替</span><span class="tm-link" data-open-kibo="${nd.kiboAltName}">${nd.kiboAltName} ↗</span></div><div style="font-size:13.2px;color:#e2e8f0;">${fmtTeamLine(nd.kiboAltBuff || "")}</div></div>` : ""}
      </div>
    </div>`;
}

function openVariantCompare(t) {
  const mask = document.createElement("div");
  mask.className = "modal-mask";
  mask.onclick = e => { if (e.target === mask) mask.remove(); };
  const box = document.createElement("div");
  box.className = "modal-box cmp-modal";
  const vs = t.variants.map(tvLv);
  const cur = teamVariantSel[t.id] || 0;
  const head = vs.map((v, i) => `<th class="cmp-col-head${i === cur ? " cur" : ""}"><div class="cmp-char-name"><span>${v.label}</span></div><span class="tm-alt-tag">${v.tag || ""}</span></th>`).join("");
  const row = (lbl, fn) => `<tr><th class="cmp-row-lbl">${lbl}</th>${vs.map(v => `<td>${fn(v)}</td>`).join("")}</tr>`;
  const ul = arr => `<ul>${(arr || []).map(x => `<li>${x}</li>`).join("")}</ul>`;
  box.innerHTML = `
    <button class="modal-close" title="關閉">×</button>
    <div class="cmp-head">
      <div class="cmp-title">⚖️ ${t.title}：陣容比較</div>
      <div class="cmp-sub">${t.levelNote || ""}</div>
    </div>
    <div class="cmp-scroll">
      <table class="cmp-tbl">
        <thead><tr><th class="cmp-row-lbl">比較項目</th>${head}</tr></thead>
        <tbody>
          ${row("💥 給主C的增益", v => v.cmp.buffs)}
          ${row("✨ 印記", v => v.cmp.marks)}
          ${row("🛡️ 保命", v => v.cmp.surv)}
          ${row("💰 需要的角色", v => v.needs || v.cmp.cost)}
          ${row("✅ 優點", v => ul(v.pros))}
          ${row("⚠️ 缺點", v => ul(v.cons))}
          ${row("", (v) => { const i = vs.indexOf(v); return `<button class="cmp-apply-btn${i === cur ? " active" : ""}" data-apply="${i}">${i === cur ? "✓ 目前顯示中" : "切換成這個陣容"}</button>`; })}
        </tbody>
      </table>
    </div>`;
  box.querySelector(".modal-close").onclick = () => mask.remove();
  box.querySelectorAll("[data-apply]").forEach(b => {
    b.onclick = () => { teamVariantSel[t.id] = parseInt(b.dataset.apply, 10); mask.remove(); render(); };
  });
  mask.appendChild(box);
  document.body.appendChild(mask);
}

function renderVariantTeamCard(t) {
  const card = document.createElement("div");
  card.className = "tm-card";
  card.id = "tm-card-" + t.id;
  const vi = Math.min(teamVariantSel[t.id] || 0, t.variants.length - 1);
  const v = tvLv(t.variants[vi]);

  const pills = t.variants.map((x, i) => `
    <button class="tm-alt-pill${i === vi ? " active" : ""}" data-var-team="${t.id}" data-var-idx="${i}">
      <span>${x.label}</span>${x.tag ? `<span class="tm-alt-tag">${x.tag}</span>` : ""}
    </button>`).join("");
  const rosterBarHtml = `
    <div class="tm-roster-bar">
      <div class="tm-roster-top">
        <span class="tm-roster-cur">🎛️ 選擇陣容（共 ${t.variants.length} 種，切換後下方全部內容跟著換）</span>
        <button class="tm-cmp-btn" data-var-cmp="${t.id}">⚖️ 並排比較</button>
      </div>
      <div class="tm-roster-rows"><div class="tm-roster-row">${pills}</div></div>
      <div style="font-size:13px;color:#cbd5e1;margin-top:6px;">需要的角色：${v.needs || ""}</div>
    </div>`;

  const flowHtml = v.nodes.map((nd, i) => tmNodeHtml(nd) + (i < v.nodes.length - 1 ? `<div class="tm-arrow" title="右側隊友提供印記與增益給左側主C">⬅</div>` : "")).join("");

  const buildRows = (v.builds || []).map((b, i) => {
    const nd = v.nodes[i] || {};
    return `
      <tr>
        <td style="font-weight:700;color:#ffffff;white-space:nowrap;">${b.name}</td>
        <td><b>${b.set}</b></td>
        <td><span class="tm-click" data-open-eq="${b.weapon}">${b.weapon}</span>${b.weaponAlt ? `<div style="font-size:13px;color:#e2e8f0;">過渡：${b.weaponAlt}</div>` : ""}</td>
        <td style="color:#f8fafc;">${b.soul}</td>
        <td style="min-width:165px;"><span class="tm-click" data-open-kibo="${b.kibo}">${b.kibo}</span><div style="font-size:12.5px;color:#cbd5e1;margin-top:3px;line-height:1.45;">${fmtTeamLine(nd.kiboBuff || "")}</div>${(b.kiboAltName || b.kiboAlt) ? `<div style="margin-top:6px;padding-top:5px;border-top:1px dashed rgba(148,163,184,0.28);font-size:12.5px;color:#e2e8f0;line-height:1.45;"><span style="color:#fde68a;font-weight:700;">平替：</span>${b.kiboAltName ? `<span class="tm-click" data-open-kibo="${b.kiboAltName}">${b.kiboAltName} ↗</span><div style="margin-top:2px;color:#cbd5e1;">${fmtTeamLine(b.kiboAltBuff || "")}</div>` : b.kiboAlt}</div>` : ""}</td>
        <td style="color:#f1f5f9;">${b.reason}</td>
      </tr>`;
  }).join("");

  const stepRows = (v.steps || []).map((st, i) => `
    <tr>
      <td style="font-weight:800;color:#38bdf8;white-space:nowrap;">${i + 1}</td>
      <td style="font-weight:700;color:#f8fafc;white-space:nowrap;">${st.actor}</td>
      <td>${st.action}</td>
      <td style="color:#fde047;font-weight:700;">${st.marks}</td>
      <td>${fmtTeamLine(st.buffs)}</td>
      <td style="color:#7dd3fc;font-weight:600;">${st.dmg}</td>
    </tr>`).join("");

  const cInfo = t.mainElem && ELEM_RULES && ELEM_RULES[t.mainElem];
  const counterHtml = (cInfo && cInfo.strong && cInfo.strong.length)
    ? `<span class="tm-counter-tag">剋制 ${cInfo.strong.map(el => (ELEM_ICONS[el] ? `<img src="${ELEM_ICONS[el]}" alt="${el}" />` : "") + el).join(" / ")} (+25%)</span>`
    : "";
  const mainElemIcon = t.mainElem && ELEM_ICONS[t.mainElem]
    ? `<img src="${ELEM_ICONS[t.mainElem]}" alt="${t.mainElem}" style="width:24px;height:24px;border-radius:50%;margin:0;" />`
    : "";
  const li = arr => (arr || []).map(x => `<li>${x}</li>`).join("");

  card.innerHTML = `
    <div class="tm-head">
      <div class="tm-title-wrap">
        ${mainElemIcon}
        <span class="tm-title">${t.title}</span>
        <span class="tm-badge ${t.tier}">${t.badge}</span>
        ${counterHtml}
      </div>
    </div>
    <div class="tm-summary">${v.summary}</div>
    ${t.levelNote ? `<div style="font-size:13px;color:#fde68a;margin:4px 0 10px;">📌 ${t.levelNote}</div>` : ""}
    ${rosterBarHtml}
    <div class="tm-pc-grid">
      <div class="tm-pc-box pros"><div class="tm-pc-lbl">✅ 這個陣容的優點</div><ul style="margin:0;padding-left:18px;">${li(v.pros)}</ul></div>
      <div class="tm-pc-box cons"><div class="tm-pc-lbl">⚠️ 這個陣容的缺點</div><ul style="margin:0;padding-left:18px;">${li(v.cons)}</ul></div>
    </div>
    <div class="tm-flow">${flowHtml}</div>
    <table class="tm-build-tbl">
      <thead><tr><th>角色</th><th>套裝</th><th>武器</th><th>靈子</th><th>奇波（含團隊／搭檔增益）</th><th>理由</th></tr></thead>
      <tbody>${buildRows}</tbody>
    </table>
    ${(t.notes && t.notes.length) ? `<div class="tm-pc-box" style="margin-top:12px;"><div class="tm-pc-lbl">📝 注意事項</div><ul style="margin:0;padding-left:18px;">${li(t.notes)}</ul></div>` : ""}
    <details class="eq-entry-details">
      <summary><span>📊 出手順序與印記流向（共 ${(v.steps || []).length} 步）</span><span class="eq-det-arrow"></span></summary>
      <div class="eq-lv-table" style="overflow-x:auto;">
        <table class="tm-step-tbl">
          <thead><tr><th>順序</th><th>角色</th><th>施放動作</th><th>印記產出／消耗</th><th>觸發的增益</th><th>技能倍率</th></tr></thead>
          <tbody>${stepRows}</tbody>
        </table>
      </div>
    </details>`;

  card.querySelectorAll("[data-var-idx]").forEach(b => {
    b.onclick = () => { teamVariantSel[t.id] = parseInt(b.dataset.varIdx, 10); render(); };
  });
  card.querySelectorAll("[data-var-cmp]").forEach(b => { b.onclick = () => openVariantCompare(t); });
  card.querySelectorAll("[data-open-eq]").forEach(el => {
    el.onclick = () => { const hit = findEquipByName(el.dataset.openEq); if (hit) openEquipModal(hit.it, hit.setObj); };
  });
  card.querySelectorAll("[data-open-kibo]").forEach(el => {
    el.onclick = () => {
      const nm = el.dataset.openKibo;
      const k = KIBO_BY_NAME[nm];
      if (k) openKiboModal(k);
      else if (KIBO_SKILLS[nm]) openKiboModal({ name: nm, num: "", elem: [], stage: "" });
    };
  });
  return card;
}

function renderTeamsPage(list) {
  const verBar = document.createElement("div");
  verBar.className = "tm-ver-bar";
  verBar.innerHTML = `
    <div><span class="tm-ver-pill">公測 Ver 1.0</span><b>2026-11-26 開服版本</b>｜以下配隊機制、印記數值與出裝皆依當期版本整理，後續遊戲改版將同步更新。</div>
  `;
  list.appendChild(verBar);

  const lvBar = document.createElement("div");
  lvBar.className = "tm-lv-bar";
  lvBar.innerHTML = `
    <span class="tm-lv-lbl">角色等級</span>
    ${[60, 70, 80].map(lv => `<button class="btn${teamHeroLv === lv ? " active" : ""}" data-tm-lv="${lv}">Lv${lv}</button>`).join("")}
    <span class="tm-lv-desc">${TEAM_LV_INFO[teamHeroLv]}｜星賜全裝｜倍率旁標示技能等級</span>`;
  lvBar.querySelectorAll("[data-tm-lv]").forEach(b => {
    b.onclick = () => { teamHeroLv = parseInt(b.dataset.tmLv, 10); render(); };
  });
  list.appendChild(lvBar);

  const bar = document.createElement("div");
  bar.className = "tm-toolbar";
  const elemBtn = (el, label) => ELEM_ICONS[el] ? `<img src="${ELEM_ICONS[el]}" alt="${el}" />${label}` : label;
  const filters = [
    ["all", `全部隊伍 (${TEAM_GUIDES.length})`],
    ["風", elemBtn("風", "風隊")],
    ["火", elemBtn("火", "火隊")],
    ["光", elemBtn("光", "光隊")],
    ["雷", elemBtn("雷", "雷隊")],
    ["暗", elemBtn("暗", "暗冰隊")],
    ["地", elemBtn("地", "地隊")],
    ["sr4", "🟣 純四星開荒"]
  ];
  bar.innerHTML = filters.map(([k, lbl]) =>
    `<button class="btn${teamFilter === k ? " active" : ""}" data-tmf="${k}">${lbl}</button>`
  ).join("");
  bar.querySelectorAll("[data-tmf]").forEach(b => {
    b.onclick = () => { teamFilter = b.dataset.tmf; render(); };
  });
  list.appendChild(bar);

  const legend = document.createElement("div");
  legend.className = "tm-legend";
  legend.innerHTML = `
    <span style="font-weight:700;color:#ffffff;">增益對象標示：</span>
    <span><span class="tg tg-team">全隊</span>全隊／友方／主控共享</span>
    <span><span class="tg tg-partner">搭檔</span>奇波僅給搭配角色</span>
    <span><span class="tg tg-self">自身</span>僅角色自身生效</span>
    <span><span class="tg tg-enemy">敵方</span>掛在敵人身上的易傷／破韌減益</span>
    <span style="margin-left:auto;font-size:13.5px;color:#e2e8f0;">💡 卡片由右向左（⬅）代表隊友把印記與增益灌給左側主C</span>
  `;
  list.appendChild(legend);

  // 傷害排名：尚未經過實測驗證，暫不顯示（原排名分數為推估，非實測）
  if (false) {
    const rankBox = document.createElement("div");
    rankBox.className = "tm-rank-box";
    const rankRows = TEAM_GUIDES.map(t => {
      const r = t.rank || 0;
      const sc = t.dpsScore || 0;
      const rt = t.ratings || {};
      const ic = t.mainElem && ELEM_ICONS[t.mainElem] ? `<img src="${ELEM_ICONS[t.mainElem]}" alt="${t.mainElem}" style="width:18px;height:18px;border-radius:50%;vertical-align:-3px;margin-right:6px;" />` : "";
      const lineup = (t.nodes || []).map(n => n.name).join(" ＋ ");
      return `
        <tr data-jump-team="tm-card-${t.id}">
          <td><span class="tm-rank-num${r <= 3 ? " r" + r : ""}">#${r}</span></td>
          <td style="font-weight:800;color:#ffffff;">${ic}${t.title}<div style="font-size:12px;color:#94a3b8;font-weight:500;">推薦陣容：${lineup}</div></td>
          <td>
            <div class="tm-bar-wrap">
              <div class="tm-bar-bg"><div class="tm-bar-fill" style="width:${sc}%;"></div></div>
              <span class="tm-bar-val">${sc} 分</span>
            </div>
          </td>
          <td style="color:#fde047;white-space:nowrap;">${rt.boss || "—"}</td>
          <td style="color:#7dd3fc;white-space:nowrap;">${rt.aoe || "—"}</td>
          <td style="color:#86efac;white-space:nowrap;">${rt.surv || "—"}</td>
        </tr>`;
    }).join("");
    rankBox.innerHTML = `
      <div class="tm-rank-head">
        <span class="tm-rank-title">🏆 地圖難度 3「躍之星湧」（怪物 Lv11～60）全隊伍傷害計算排名總覽（由高至低）</span>
        <span class="tm-rank-note">統一基準：Lv.70~80・0+1 金武・中性無剋制環境單輪 DPS 推算（遇剋制屬性再 ×1.25）｜點擊任一列快速跳轉</span>
      </div>
      <div style="overflow-x:auto;">
        <table class="tm-rank-tbl">
          <thead>
            <tr><th>排名</th><th>隊伍與推薦陣容</th><th>綜合傷害指數</th><th>對單 BOSS</th><th>對群清雜</th><th>地圖難度 3「躍之星湧」 生存</th></tr>
          </thead>
          <tbody>${rankRows}</tbody>
        </table>
      </div>
    `;
    rankBox.querySelectorAll("[data-jump-team]").forEach(tr => {
      tr.onclick = () => {
        const el = document.getElementById(tr.dataset.jumpTeam);
        if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
      };
    });
    list.appendChild(rankBox);
  }

  const shown = TEAM_GUIDES.filter(t => {
    if (teamFilter === "all") return true;
    if (teamFilter === "sr4") return t.tier === "sr4";
    return t.mainElem === teamFilter || (t.extraElems || []).includes(teamFilter);
  });

  shown.forEach(t => {
    if (t.variants && t.variants.length) {
      list.appendChild(renderVariantTeamCard(t));
      return;
    }
    const card = document.createElement("div");
    card.className = "tm-card";
    card.id = "tm-card-" + t.id;

    // Resolve active 3 nodes for this team
    const activeNodes = t.nodes.map((baseNd, idx) => {
      const selKey = t.id + "_" + idx;
      const altIdx = (selKey in teamNodeSel) ? teamNodeSel[selKey] : -1;
      const alts = baseNd.alts || [];
      return (altIdx >= 0 && alts[altIdx]) ? { nd: alts[altIdx], baseNd, idx, altIdx, isAlt: true } : { nd: baseNd, baseNd, idx, altIdx: -1, isAlt: false };
    });
    const anyAlt = activeNodes.some(x => x.isAlt);

    // Build top Roster Switcher Bar (ABOVE Pros/Cons & Cards so everything below stays 100% consistent!)
    const replaceable = activeNodes.filter(x => (x.baseNd.alts || []).length > 0);
    let rosterBarHtml = "";
    if (replaceable.length > 0) {
      const lineupStr = activeNodes.map(x => x.isAlt ? `<b>${x.nd.name}（替換）</b>` : x.nd.name).join(" ＋ ");
      const rowsHtml = replaceable.map(x => {
        const selKey = t.id + "_" + x.idx;
        const alts = x.baseNd.alts || [];
        const defPill = `
          <button class="tm-alt-pill${x.altIdx === -1 ? " active" : ""}" data-alt-key="${selKey}" data-alt-idx="-1">
            ${x.baseNd.img ? `<img src="${x.baseNd.img}" alt="${x.baseNd.name}" referrerpolicy="no-referrer" />` : ""}
            <span>${x.baseNd.name}</span>
            <span class="tm-alt-tag">推薦</span>
          </button>`;
        const altPills = alts.map((a, ai) => `
          <button class="tm-alt-pill${x.altIdx === ai ? " active" : ""}" data-alt-key="${selKey}" data-alt-idx="${ai}">
            ${a.img ? `<img src="${a.img}" alt="${a.name}" referrerpolicy="no-referrer" />` : ""}
            <span>${a.name}</span>
            ${a.tag ? `<span class="tm-alt-tag">${a.tag}</span>` : ""}
          </button>`).join("");
        return `
          <div class="tm-roster-row">
            <span class="tm-roster-slot">第 ${x.idx + 1} 位替換：</span>
            ${defPill}${altPills}
            <button class="tm-cmp-btn" data-cmp-team="${t.id}" data-cmp-node="${x.idx}">⚖️ 並排比較 (${alts.length + 1}人)</button>
          </div>`;
      }).join("");
      rosterBarHtml = `
        <div class="tm-roster-bar">
          <div class="tm-roster-top">
            <span class="tm-roster-cur">🎛️ 目前陣容配置：${lineupStr}</span>
            ${anyAlt ? `<button class="tm-reset-btn" data-reset-team="${t.id}">↺ 恢復推薦陣容</button>` : `<span style="font-size:12.5px;color:#94a3b8;">切換隊員後，下方優缺點、角色卡片與配裝表將同步聯動更新</span>`}
          </div>
          <div class="tm-roster-rows">${rowsHtml}</div>
        </div>`;
    }

    // Dynamic Pros & Cons matching the currently selected 3 characters!
    let dynPros = t.pros || "";
    let dynCons = t.cons || "";
    if (anyAlt) {
      const changed = activeNodes.filter(x => x.isAlt);
      const prosParts = changed.map(x => {
        const c = x.nd.cmp || {};
        return `<b>改用【${x.nd.name}】替換 ${x.baseNd.name}</b>：${c.verdict || ""}（傷害：${c.dmg || "—"}；印記：${c.marks || "—"}；地圖難度 3「躍之星湧」 生存：${c.surv || "—"}）。`;
      });
      const consParts = changed.map(x => {
        const c = x.nd.cmp || {};
        const defC = x.baseNd.cmp || {};
        return `<b>相較原推薦【${x.baseNd.name}】的取捨</b>：原配置為「${defC.dmg || x.baseNd.role} / ${defC.surv || ""}」，換上 ${x.nd.name} 後請留意（${c.cost || ""}；套裝改穿「${x.nd.setName} 4件」、奇波「${x.nd.kiboName}」）。`;
      });
      dynPros = prosParts.join("<br>");
      dynCons = consParts.join("<br>") + (t.cons ? `<div style="margin-top:5px;opacity:0.88;">• 基礎隊伍注意：${t.cons}</div>` : "");
    }

    // Clean 3-character flow cards (switcher moved cleanly to roster bar above!)
    const flowHtml = activeNodes.map((x, idx) => {
      const nd = x.nd;
      const isStarborne = nd.name === "星臨者";
      const ava = nd.img
        ? `<div class="tm-ava-wrap r${nd.rarity}"><img class="tm-ava${isStarborne ? "" : " zoom"}" src="${nd.img}" alt="${nd.name}" loading="lazy" referrerpolicy="no-referrer" /></div>`
        : `<div class="tm-ava-placeholder" title="主角 星臨者">✦</div>`;
      const elemsHtml = (nd.elems || []).map(el => ELEM_ICONS[el] ? `<img src="${ELEM_ICONS[el]}" alt="${el}" title="${el}" />` : "").join("");
      const roleIcon = nd.roleType === "dps" ? "👑 " : (nd.roleType === "sub" ? "⚔️ " : "✨ ");
      const skLis = (nd.skillBuffs || []).map(line => `<li>${fmtTeamLine(line)}</li>`).join("");

      const nodeHtml = `
        <div class="tm-node ${nd.roleType}">
          <div class="tm-node-top">
            ${ava}
            <div class="tm-node-info">
              <div class="tm-node-name">
                <span>${nd.name}</span>
                <span class="tm-node-elems">${elemsHtml}</span>
                ${x.isAlt ? `<span class="tm-alt-tag" style="margin-left:auto;">已替換</span>` : ""}
              </div>
              <span class="tm-role-tag ${nd.roleType}">${roleIcon}${nd.role}</span>
            </div>
          </div>
          <div class="tm-src-box">
            <div class="tm-src-lbl"><span>👤 角色技能（誰提供／消耗）</span></div>
            <ul>${skLis}</ul>
          </div>
          <div class="tm-src-box">
            <div class="tm-src-lbl"><span>🛡️ 套裝：${nd.setName} 4件</span></div>
            <div>${fmtTeamLine(nd.setBuff)}</div>
          </div>
          <div class="tm-src-box">
            <div class="tm-src-lbl">
              <span>🐾 搭配奇波</span>
              <span class="tm-link" data-open-kibo="${nd.kiboName}">${nd.kiboName} ↗</span>
            </div>
            <div>${fmtTeamLine(nd.kiboBuff)}</div>
          </div>
        </div>
      `;
      return idx < activeNodes.length - 1 ? nodeHtml + `<div class="tm-arrow" title="右側隊友提供印記與增益給左側主C">⬅</div>` : nodeHtml;
    }).join("");

    // Dynamic Build Table synced with activeNodes!
    const buildRows = activeNodes.map((x, idx) => {
      const baseB = (t.builds || [])[idx] || {};
      const nd = x.nd;
      const nm = x.isAlt ? `${nd.name} <span class="tm-alt-tag">替換</span>` : (baseB.name || nd.name);
      const setNm = x.isAlt ? nd.setName : (baseB.set || nd.setName);
      const setAlt = x.isAlt ? "" : (baseB.setAlt || "");
      const wep = x.isAlt ? (nd.weapon || "深庭箴言") : (baseB.weapon || "");
      const wepAlt = x.isAlt ? (nd.weaponAlt || "") : (baseB.weaponAlt || "");
      const soul = x.isAlt ? (nd.soul || "星之意志 / 今日風平浪靜") : (baseB.soul || "");
      const kibo = x.isAlt ? nd.kiboName : (baseB.kibo || nd.kiboName);
      const kb = nd.kiboBuff || "";
      const kiboAlt = x.isAlt ? (nd.kiboAlt || "") : (baseB.kiboAlt || "");
      const reason = x.isAlt ? ((nd.cmp && nd.cmp.verdict) || nd.setBuff || "") : (baseB.reason || "");
      return `
      <tr>
        <td style="font-weight:700;color:#ffffff;white-space:nowrap;">${nm}</td>
        <td><b>${setNm}</b>${setAlt ? `<div style="font-size:13px;color:#e2e8f0;">${setAlt}</div>` : ""}</td>
        <td><span class="tm-click" data-open-eq="${wep}">${wep}</span>${wepAlt ? `<div style="font-size:13px;color:#e2e8f0;">過渡：${wepAlt}</div>` : ""}</td>
        <td style="color:#f8fafc;">${soul}</td>
        <td style="min-width:165px;"><span class="tm-click" data-open-kibo="${kibo}">${kibo}</span>${kb ? `<div style="font-size:12.5px;color:#cbd5e1;margin-top:3px;line-height:1.45;">${fmtTeamLine(kb)}</div>` : ""}${kiboAlt ? `<div style="font-size:13px;color:#e2e8f0;margin-top:3px;">平替：${kiboAlt}</div>` : ""}</td>
        <td style="color:#f1f5f9;">${reason}</td>
      </tr>
    `;
    }).join("");

    const stepRows = (t.steps || []).map((st, i) => `
      <tr>
        <td style="font-weight:800;color:#38bdf8;white-space:nowrap;">Step ${i + 1}</td>
        <td style="font-weight:700;color:#f8fafc;white-space:nowrap;">${st.actor}</td>
        <td>${st.action}</td>
        <td style="color:#fde047;font-weight:700;white-space:nowrap;">${st.marks}</td>
        <td>${fmtTeamLine(st.buffs)}</td>
        <td style="color:#7dd3fc;font-weight:600;">${st.dmg}</td>
      </tr>
    `).join("");

    const cInfo = t.mainElem && ELEM_RULES && ELEM_RULES[t.mainElem];
    const counterHtml = (cInfo && cInfo.strong && cInfo.strong.length)
      ? `<span class="tm-counter-tag">剋制 ${cInfo.strong.map(el => (ELEM_ICONS[el] ? `<img src="${ELEM_ICONS[el]}" alt="${el}" />` : "") + el).join(" / ")} (+25%)</span>`
      : "";
    const mainElemIcon = t.mainElem && ELEM_ICONS[t.mainElem]
      ? `<img src="${ELEM_ICONS[t.mainElem]}" alt="${t.mainElem}" style="width:24px;height:24px;border-radius:50%;margin:0;" />`
      : "";
    const rankPill = "";

    card.innerHTML = `
      <div class="tm-head">
        <div class="tm-title-wrap">
          ${mainElemIcon}
          <span class="tm-title">${t.title}</span>
          ${rankPill}
          <span class="tm-badge ${t.tier}">${t.badge}</span>
          ${counterHtml}
        </div>
      </div>
      <div class="tm-summary">${t.summary}</div>
      ${rosterBarHtml}
      ${(dynPros || dynCons) ? `
        <div class="tm-pc-grid">
          <div class="tm-pc-box pros"><div class="tm-pc-lbl">✅ 目前陣容優點（含地圖難度 3「躍之星湧」 評估）</div><div>${dynPros}</div></div>
          <div class="tm-pc-box cons"><div class="tm-pc-lbl">⚠️ 目前陣容缺點與注意事項</div><div>${dynCons}</div></div>
        </div>
      ` : ""}
      <div class="tm-flow">${flowHtml}</div>
      <table class="tm-build-tbl">
        <thead>
          <tr><th>角色</th><th>畢業套裝</th><th>推薦武器</th><th>靈子</th><th>奇波（含團隊／搭檔增益）</th><th>推薦理由</th></tr>
        </thead>
        <tbody>${buildRows}</tbody>
      </table>
      <details class="eq-entry-details">
        <summary><span>📊 推薦陣容實戰循環流程與技能倍率表（共 ${(t.steps || []).length} 步）</span><span class="eq-det-arrow"></span></summary>
        <div class="eq-lv-table" style="overflow-x:auto;">
          <table class="tm-step-tbl">
            <thead>
              <tr><th>順序</th><th>角色</th><th>施放動作</th><th>印記產出／消耗</th><th>觸發增傷與機制</th><th>技能倍率</th></tr>
            </thead>
            <tbody>${stepRows}</tbody>
          </table>
        </div>
      </details>
    `;

    card.querySelectorAll("[data-alt-key]").forEach(btn => {
      btn.onclick = () => {
        teamNodeSel[btn.dataset.altKey] = parseInt(btn.dataset.altIdx, 10);
        render();
      };
    });
    card.querySelectorAll("[data-reset-team]").forEach(btn => {
      btn.onclick = () => {
        const prefix = btn.dataset.resetTeam + "_";
        Object.keys(teamNodeSel).forEach(k => { if (k.startsWith(prefix)) delete teamNodeSel[k]; });
        render();
      };
    });
    card.querySelectorAll("[data-cmp-team]").forEach(btn => {
      btn.onclick = () => {
        const tid = btn.dataset.cmpTeam;
        const nidx = parseInt(btn.dataset.cmpNode, 10);
        const target = TEAM_GUIDES.find(x => x.id === tid);
        if (target) openAltCompareModal(target, nidx);
      };
    });
    card.querySelectorAll("[data-open-eq]").forEach(el => {
      el.onclick = () => {
        const hit = findEquipByName(el.dataset.openEq);
        if (hit) openEquipModal(hit.it, hit.setObj);
      };
    });
    card.querySelectorAll("[data-open-kibo]").forEach(el => {
      el.onclick = () => {
        const nm = el.dataset.openKibo;
        const k = KIBO_BY_NAME[nm];
        if (k) openKiboModal(k);
        else if (KIBO_SKILLS[nm]) openKiboModal({ name: nm, num: "", elem: [], stage: "" });
      };
    });

    list.appendChild(card);
  });
}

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

  if (section === "teams") {
    renderTeamsPage(list);
    return;
  }

  if (section === "equip") {
    renderEquipPage(list);
    return;
  }

  if (section === "elem") {
    renderElemPage(list);
    return;
  }

  if (section === "home") {
    const hero = document.createElement("section");
    hero.className = "home-banner";
    hero.innerHTML = `
      <div class="home-banner-head">
        <h2>🏡 50 等家園畢業視覺化配置圖</h2>
        <a class="btn" href="assets/home/home_placement_hd.png" target="_blank" rel="noopener">🔍 開啟原圖放大</a>
      </div>
      <a href="assets/home/home_placement_hd.png" target="_blank" rel="noopener" style="display:block;width:100%;">
        <img class="home-banner-img" src="assets/home/home_placement_hd.png" alt="50等家園畢業視覺化配置圖" />
      </a>
    `;
    list.appendChild(hero);
    document.getElementById("stats").textContent = "50 等家園畢業視覺化配置圖（總計 20 隻，點擊圖片可開原圖放大）";
    return;
    const HI = n => `assets/home/icon/tex_icon_hometalentitem_${n}.png`;
    const KI = id => `assets/home/kibo/tex_icon_pet_${id}.png`;
    const steps = [
      ["#4ade80", "type_plant", "① 種田＋牧場", "金麥／新月薯／紅茄｜牧場只放成年體"],
      ["#facc15", "pengrenguo", "② 加工料理", "小份波波餅餵全場｜燉菜／千層／音樂盒"],
      ["#f87171", "gongzuotai", "③ 等漲價出售", "依漲幅排序｜專挑 +35% 出貨"],
      ["#c084fc", "hatch", "④ 商店每週必換", "S：水滴／幻彩／圖譜｜A：好感禮／星語果"],
    ];
    const ranch = [["500209", "森境鹿", "靈獸之角／軟絨"], ["500134", "加杜", "靈角／軟絨／醇奶"], ["500039", "炎灼角羊", "高價角絨素材"], ["500056", "風翼獅鷲", "產蛋＋高價素材"]];
    const tiers = [
      ["#ef4444", "#fff", "S 必買", "原初水滴、幻彩星結卡（必出特殊）、織造圖譜、追憶絲緒"],
      ["#f97316", "#fff", "A 換滿", "角色好感禮物（好感 6 送專屬奇波）、星語果、潛能訓練補給"],
      ["#3b82f6", "#fff", "B 依需", "角色／武器養成材料（50 等全買約 500 萬，55 等再 +200 萬）"],
      ["#e2e8f0", "#0f172a", "C 餘裕", "奇波蛋（性價比低，有餘裕再買）；珍貴記憶可做滿抽"],
      ["#facc15", "#1c1917", "避坑", "家園圖騰每種買 1 個擺著就好！升到 10 級才 +2% 屬傷，極耗幣"],
    ];
    const banner = document.createElement("section");
    banner.className = "hov";
    banner.innerHTML = `
      <div class="hov-head">
        <div>
          <h2>🏡 牧場・種田・商店（50 等家園畢業）</h2>
          <p class="hov-sub">牧場防雷鐵則＋種田料理＋每週 1,000 萬家園幣生產線</p>
        </div>
        <a class="btn hov-dl" href="assets/home/home_placement_hd.png" target="_blank" rel="noopener">🖼 整張放置圖（PNG 2400×1620）</a>
      </div>
      <div class="hov-flow">
        ${steps.map(([c, ic, t, d]) => `<div class="hov-step" style="border-color:${c}"><img src="${HI(ic)}" alt="" /><div><b style="color:${c}">${t}</b><span>${d}</span></div></div>`).join("")}
      </div>
      <div class="hov-cols">
        <div class="hov-box" style="border-color:#f97316">
          <h3 style="color:#fdba74">二、牧場鐵則：別放幼年體！</h3>
          <p class="hov-sub2">每日單隻產量（放錯直接少掉 1/3）</p>
          <div class="hov-bars">
            <div class="hov-bar"><span style="color:#fca5a5">幼年體</span><div class="track"><div class="fill" style="width:66.7%;background:#b91c1c">80 個／天（−33%）</div></div></div>
            <div class="hov-bar"><span style="color:#86efac">成年體</span><div class="track"><div class="fill" style="width:100%;background:#15803d">120 個／天（推薦）</div></div></div>
          </div>
          <p class="hov-note">同產出奇波可互換，一律優先放「成長階段最高」的個體。</p>
          <p class="hov-sub2" style="color:#fde68a">空位首推賺錢主力（強化素材各放 3 隻，剩下的空位放這 4 隻）</p>
          <div class="hov-ranch-kibos">
            ${ranch.map(([id, nm, d]) => `<div class="hov-rk"><img src="${KI(id)}" alt="${nm}" /><b>${nm}</b><span>${d}</span></div>`).join("")}
          </div>
          <p class="hov-sub2" style="color:#86efac">必記操作與防雷技巧</p>
          <ul>
            <li>每日看板優先挑<strong>弗利斯城邦</strong>，早點解鎖靈角擺飾、軟絨圍巾</li>
            <li>建築減法：製革鋪、紡織鋪各留 1 座最高階；煉金台直接拆掉</li>
            <li>清單排序：礦場／林果園／祭壇收起再重放，手動加工台就會排到最上面</li>
            <li>領蛋跳動畫：人在家園外，從大地圖點「家園中樞」領取</li>
            <li>防罷工：<strong>千萬不要在家園裡下線</strong>，下線前先傳回大地圖</li>
            <li>刷異色：等磨粉時騎坐騎傳送全圖（100 m 偵測，切角色可刷新）</li>
          </ul>
        </div>
        <div class="hov-box" style="border-color:#facc15">
          <h3 style="color:#fde047">三、種田優先級＋料理「一吃三賣」</h3>
          <p class="hov-sub2">每日買滿全種（5 主力＋高麗菜）</p>
          <ul>
            <li><strong>T0</strong> 金麥（買滿 250）：1 星做波波餅養全場</li>
            <li><strong>T1</strong> 新月薯（馬鈴薯）＋派派種子</li>
            <li><strong>T2</strong> 紅茄（100）＋狼椒（100）</li>
            <li><strong>T3</strong> 玉米（150）＋高麗菜（每日約 30 顆）</li>
            <li>雲綿、月麻不必種；栗栗花小鋪的果樹種子要買</li>
            <li>白天丟 1 星進小屋，睡前丟高星過夜；每週找呱呱買便宜白糖和鹽</li>
          </ul>
          <p class="hov-sub2" style="margin-top:12px">料理＆加工品（勾選優先高品質，等 +35% 再賣）</p>
          <ul>
            <li>餵食唯一：<strong>小份波波餅</strong>（只用金麥）</li>
            <li>賣錢 ①：<strong>暖洋洋燉菜</strong>（性價比最高）</li>
            <li>賣錢 ②：<strong>金麥腿扒千層</strong>（與燉菜合佔 6 成收入）</li>
            <li>賣錢 ③：<strong>珍珠薯泥</strong>（消耗醇厚的奶）</li>
            <li>餘料消化：跑得快、新月燉肉、金麥麵包</li>
            <li>加工首選：【金】旋轉小馬音樂盒</li>
            <li>避坑：璐璐卡愛心藥膳（飽食度反而變低）</li>
          </ul>
        </div>
      </div>
        <div class="hov-box" style="border-color:#a855f7">
          <h3 style="color:#d8b4fe">四、每週家園商店兌換優先級（上限 1,000 萬）</h3>
          <div class="hov-tiers">
            ${tiers.map(([c, fg, t, d]) => `<div class="hov-tier" style="border-color:${c}"><b style="background:${c};color:${fg}">${t}</b><span>${d}</span></div>`).join("")}
          </div>
        </div>
    `;
    const LV_COLOR = { 1: "#60a5fa", 2: "#c084fc", 3: "#facc15" };
    const LV_NAME = { 1: "藍", 2: "紫", 3: "金" };
    const ROMAN = { 1: "I", 2: "II", 3: "III" };
    const sec = document.createElement("section");
    sec.className = "hp";
    const JOB_COLOR = { "燃火": "#fb7185", "伐木": "#a3e635", "耕種": "#4ade80", "採礦": "#facc15", "鍛造": "#fb923c", "手工": "#c084fc", "元素": "#2dd4bf", "澆水": "#38bdf8", "照料": "#f472b6" };
    let shown = 0;
    const rows = HOME_GUIDE.map(h => {
      const hay = (h.cat + " " + h.count + " " + h.pick + " " + h.skills.map(s => s.name + " " + s.desc).join(" ") + " " + h.kibos.join(" ")).toLowerCase();
      if (q && !hay.includes(q)) return "";
      shown++;
      const jc = JOB_COLOR[h.cat] || "#38bdf8";
      const n = (h.count.match(/\d+/) || [""])[0];
      const extra = (h.count.match(/（(.*)）/) || ["", ""])[1];
      const skills = h.skills.map(s => {
        const lv = s.lv || 3;
        const alt = s.name.includes("備選");
        const name = s.name.replace(/（(優先|備選)）/, "");
        const vals = (s.lvVals || []).map((v, i) => `<i style="color:${LV_COLOR[i + 1]}">${v}</i>`).join(" / ");
        return `
          <div class="hp-sk" style="--lc:${LV_COLOR[lv]}">
            <div class="sk-badge"><img src="assets/home/icon/tex_icon_hometalentitem_hire_type_${s.tp || 1}_big.png" alt="" /><b>${ROMAN[lv]}</b></div>
            <div class="hp-sk-body">
              <small>${LV_NAME[lv]}色技能 Lv${lv}${alt ? "・備選" : ""}</small>
              <div class="hp-sk-name">${name}</div>
              <div class="hp-sk-desc">${s.desc || ""}</div>
              ${vals ? `<div class="hp-sk-vals">Lv1～3：${vals}</div>` : ""}
            </div>
          </div>`;
      }).join("");
      const kibos = (h.kiboInfo || []).map(ki => {
        const k = KIBO_BY_NAME[ki.name];
        if (!k) return "";
        return `<div class="hp-kb"><img src="assets/home/kibo/tex_icon_pet_${ki.id}.png" alt="${k.name}" loading="lazy" /><b>${k.name}</b><span>${k.stage}</span></div>`;
      }).join("") || '<div class="hp-kb hp-todo"><div class="ph">？</div><b>推薦待補</b></div>';
      return `
        <div class="hp-card" style="--jc:${jc}">
          <div class="hp-kibos">${kibos}</div>
          <div class="hp-main">
            <div class="hp-head">
              <img src="${h.icon}" alt="" />
              <b class="hp-name">${h.cat}</b>
              <span class="hp-cnt">×<b>${n}</b></span>
              ${extra ? `<span class="hp-extra">${extra}</span>` : ""}
              ${h.offDuty ? '<span class="hp-off">平時不上場</span>' : ""}
            </div>
            <div class="hp-skills">${skills}</div>
          </div>
        </div>`;
    }).join("");
    sec.innerHTML = `
      <h2 class="hp-title">🐾 一、家園放置（共 20 隻）</h2>
      <ul class="hp-rules">
        <li>全部設定<b>「精確派駐」</b>。</li>
        <li>工種評分 <b>≥ 50</b> 就能上場，<b>評分越高越好</b>；工作評分不受等級、進化影響。</li>
        <li>技能顏色＝技能等級：<b style="color:#60a5fa">藍 Lv1</b>、<b style="color:#c084fc">紫 Lv2</b>、<b style="color:#facc15">金 Lv3</b>。同一技能優先放金色的個體。</li>
        <li>標<b style="color:#fb923c">平時不上場</b>的工種：加工時先不派駐，做完、領取前再派駐（省飽食度）。</li>
      </ul>
      <div class="hp-list">${rows}</div>`;
    list.appendChild(sec);
    banner.style.marginTop = "22px";
    list.appendChild(banner);
    document.getElementById("stats").textContent = `家園放置推薦：共 ${shown} / ${HOME_GUIDE.length} 種工作類別（總計建議放置 20 隻，其中燃火／手工／鍛造 4 隻平時不上場）`;
    return;
  }

  if (filter === "bond") {
    EXTRA.bond.forEach(b => {
      if (pokedexElem && !(b.elem || []).includes(pokedexElem)) return;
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
      if (pokedexElem && !(eg.elem || []).includes(pokedexElem)) return;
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
      if (pokedexElem && !(st.elem || []).includes(pokedexElem)) return;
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
    if (filter === "story" && !meta.tags.includes("story")) return;
    if (filter === "unowned" && kibos.every(k => owned.has(k.num + "_" + k.name))) return;
    if (pokedexElem && !kibos.some(k => (k.elem || []).includes(pokedexElem))) return;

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
      if (meta.tags.includes("item")) head.innerHTML += '<span class="badge b-item">🛒 需先購買進化道具才能進化</span>';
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

let pokedexElem = "";
const POKEDEX_ELEMS = ["火", "水", "冰", "雷", "木", "風", "地", "光", "暗", "無"];
function initPokedexElemFilters() {
  const wrap = document.getElementById("pokedexElemFilters");
  if (!wrap) return;
  wrap.innerHTML = `<span style="font-size:13px;color:#94a3b8;font-weight:700;margin-right:2px;">屬性篩選：</span>` +
    `<button class="btn elem-fbtn${pokedexElem === "" ? " active" : ""}" data-pelem="" style="padding:5px 11px;font-size:13px;">全屬性</button>` +
    POKEDEX_ELEMS.map(el => `
      <button class="btn elem-fbtn${pokedexElem === el ? " active" : ""}" data-pelem="${el}" style="padding:4px 10px 4px 6px;font-size:13px;display:inline-flex;align-items:center;gap:5px;">
        ${ELEM_ICONS[el] ? `<img src="${ELEM_ICONS[el]}" alt="${el}" style="width:17px;height:17px;border-radius:50%;margin:0;" />` : ""}${el}
      </button>`).join("");
  wrap.querySelectorAll("[data-pelem]").forEach(b => {
    b.onclick = () => {
      const el = b.dataset.pelem;
      pokedexElem = (pokedexElem === el && el !== "") ? "" : el;
      initPokedexElemFilters();
      render();
    };
  });
}

document.querySelectorAll("#pokedexFilters .btn").forEach(b => {
  b.onclick = () => {
    document.querySelectorAll("#pokedexFilters .btn").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    filter = b.dataset.filter;
    render();
  };
});
initPokedexElemFilters();
document.getElementById("search").oninput = render;
const urlTab = new URLSearchParams(location.search).get("tab");
if (urlTab) {
  const tb = document.querySelector(`.main-tab[data-section="${urlTab}"]`);
  if (tb) tb.click();
} else {
  render();
}
(() => {
  const b = document.getElementById("toTop");
  // 只在「奇波圖鑑」「裝備圖鑑」「角色配隊」顯示
  const TOP_TABS = ["pokedex", "equip", "teams"];
  const upd = () => {
    const t = document.querySelector(".main-tab.active");
    b.classList.toggle("show", !!t && TOP_TABS.includes(t.dataset.section) && window.scrollY > 400);
  };
  window.addEventListener("scroll", upd, { passive: true });
  document.querySelectorAll(".main-tab").forEach(t => t.addEventListener("click", upd));  // 分頁的 onclick 先註冊、先執行，這裡讀到的已是新分頁
  b.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
  upd();
})();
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

with open(os.path.join(out_dir, "data", "team_guides.json"), "r", encoding="utf-8") as f:
    team_guides_data = json.load(f)

html_final = (
    html_template
    .replace("__DATA__", json.dumps(chains, ensure_ascii=False))
    .replace("__EXTRA__", json.dumps(extra_data, ensure_ascii=False))
    .replace("__ELEM_ICONS__", json.dumps(elem_icons, ensure_ascii=False))
    .replace("__HOME_GUIDE__", json.dumps(home_guide, ensure_ascii=False))
    .replace("__KIBO_SKILLS__", json.dumps(kibo_skills, ensure_ascii=False))
    .replace("__EQUIPMENT__", json.dumps(equipment_data, ensure_ascii=False))
    .replace("__TEAM_GUIDES__", json.dumps(team_guides_data, ensure_ascii=False))
)
with open(out_html, "w", encoding="utf-8") as f:
    f.write(html_final)
print("Generated HTML:", out_html, "Chains:", len(chains))
