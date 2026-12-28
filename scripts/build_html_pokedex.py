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

# 孵蛋獲得：奇波 → 卡片上寫的對應蛋（依遊戲 pet_egg／egg_poolitem 孵化池；恆光之蛋·自選只含前 6 隻）
hatch_egg = {
    "導電螳": "雷光之蛋／恆光之蛋可自選",
    "雪球": "絨雪之蛋／恆光之蛋可自選",
    "青華幼狐": "灼華之蛋／恆光之蛋可自選",
    "鷹嘴獸": "風翼之蛋／恆光之蛋可自選",
    "寶藍雛龍": "寶藍之蛋／恆光之蛋可自選",
    "熾龍仔": "熾炎之蛋／恆光之蛋可自選",
    "幼雷爪翼": "雷光之蛋",
    "小雪狼": "小雪狼蛋／絨雪之蛋",
    "小芽狐": "小芽狐蛋",
    "焰哞哞": "焰哞哞蛋／灼華之蛋／熾炎之蛋",
    "河狸仔": "河狸仔蛋／寶藍之蛋",
}
buy_item = ["霧黏蛙", "覆甲犰", "穿甲蜥", "赤晶甲", "咩嗚狼", "拉加野豬", "灼加野豬", "三角蜥", "影蝠", "幻蝶", "雷咚咚"]
main_story = ["灰葉苗雞", "菜雞", "烏爾"]
starters = ["小芽狐", "焰哞哞", "河狸仔"]

for c in chains:
    names = " ".join(x["name"] for x in c if x["type"] == "kibo")
    tags = []
    if any(k in names for k in starters):
        tags.append("starter")
    egg = next((v for k, v in hatch_egg.items() if k in names), None)
    if egg:
        tags.append("hatch")
    if any(k in names for k in buy_item):
        tags.append("item")
    if any(k in names for k in main_story):
        tags.append("story")
    meta = {"type": "meta", "tags": tags}
    if egg:
        meta["egg"] = egg
    c.append(meta)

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
  h1 b { display: block; margin-left: -.5em; font-size: 32px; line-height: 1.3; letter-spacing: .04em; }
  h1 em { display: block; margin-bottom: 4px; font: 700 21px/1.3 Georgia, "Times New Roman", serif; letter-spacing: .02em; }
  h1 span { display: block; font-size: 15px; line-height: 1.4; }
  .sub { color: var(--muted); font-size: 13px; margin-bottom: 14px; }
  .top-bar { position: sticky; top: 0; z-index: 40; background: var(--bg); padding-top: 10px; margin-bottom: 18px; }
  .main-tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; border-bottom: 2px solid var(--border); padding-bottom: 12px; }
  /* 手機：分頁排成一行左右滑，固定在頂端時只佔一行；切換鈕固定在這行最右邊 */
  @media (max-width: 600px) {
    /* 手機只固定分頁這一行；奇波的搜尋、篩選列跟著內容捲走，留畫面給內容 */
    .top-bar { display: contents; }
    .main-tabs { position: sticky; top: 0; z-index: 40; background: var(--bg); padding-top: 8px; }
    .controls { margin-top: 10px; }
    .chain-list { margin-top: 14px; }
    .main-tabs { flex-wrap: nowrap; overflow-x: auto; gap: 6px; padding-bottom: 8px; scrollbar-width: none; }
    .main-tabs > .main-tab, .main-tabs > .main-tab-link { flex-shrink: 0; padding: 8px 12px; font-size: 14px; }
    .main-tabs > .theme-toggle { position: sticky; right: 0; width: 38px; height: 38px; }
  }
  .main-tab { padding: 10px 18px; border-radius: 10px; border: 1px solid var(--border); background: var(--card); color: #cbd5e1; cursor: pointer; font-size: 15px; font-weight: bold; transition: .15s; }
  @media (min-width: 601px) and (max-width: 1600px) { .main-tabs { gap: 6px; } .main-tab { padding: 9px 11px; font-size: 14px; } }   /* 9 個分頁＋亮暗按鈕排在同一行 */
  .main-tab:hover { border-color: var(--accent); color: #fff; }
  .main-tab.active { background: linear-gradient(90deg, #0284c7, #2563eb); border-color: #38bdf8; color: #fff; box-shadow: 0 2px 10px rgba(2,132,199,0.35); }
  .main-tab-link { padding: 10px 18px; border-radius: 10px; border: 1px solid var(--border); background: var(--card); color: #cbd5e1; font-size: 15px; font-weight: bold; text-decoration: none; transition: .15s; }
  .main-tab-link:hover { border-color: var(--accent); color: #fff; }
  .hidden { display: none !important; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 0; background: rgba(15,23,42,0.95); padding: 10px 0; border-bottom: 1px solid var(--border); }
  .controls input { padding: 8px 12px; border-radius: 8px; border: 1px solid var(--border); background: var(--card); color: var(--text); font-size: 14px; width: 220px; }
  .btn { padding: 7px 13px; border-radius: 8px; border: 1px solid var(--border); background: var(--card); color: var(--text); cursor: pointer; font-size: 13px; transition: .15s; }
  .btn:hover { border-color: var(--accent); }
  .btn.active { background: #0284c7; border-color: #38bdf8; color: #fff; font-weight: bold; }
  .stats { margin-left: auto; font-size: 13px; color: var(--muted); }
  .chain-list { display: flex; flex-direction: column; gap: 12px; }
  .chain-list.bond-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); }
  .chain-list.bond-grid .chain-flow { justify-content: center; }
  .chain-list.bond-grid .chain-card { background: linear-gradient(180deg, rgba(157,23,77,0.22), var(--card) 45%); border-color: rgba(244,114,182,0.35); }
  .chain-list.bond-grid .kibo.kibo-bond { width: 100%; }
  .chain-list.bond-grid .kibo.kibo-bond > img { width: 120px; height: 120px; }
  .bond-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
  .bond-char { font-size: 16px; font-weight: bold; color: #fbcfe8; }
  .bond-lv { font-size: 11px; padding: 2px 9px; border-radius: 999px; background: #9d174d; color: #fce7f3; white-space: nowrap; }
  .chain-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }
  .chain-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
  .badge { font-size: 14px; padding: 3px 10px; border-radius: 999px; font-weight: bold; }
  .b-starter { background: #1d4ed8; color: #dbeafe; }
  .b-hatch { background: #4c1d95; color: #e9d5ff; }
  .b-item { background: #78350f; color: #fde68a; }
  .b-story { background: #064e3b; color: #a7f3d0; }
  .b-legend { background: linear-gradient(90deg, #b45309, #d97706); color: #fef3c7; }
  .b-weekly { background: #6d28d9; color: #ede9fe; }
  .b-normal { background: #334155; color: #cbd5e1; }
  /* 家園放置（版面照 50 等家園配置圖） */
  .hm { display: flex; flex-direction: column; gap: 18px; font-size: 15px; line-height: 1.55; color: #ffffff; font-weight: bold; }   /* 原配置圖全部是粗體 */
  .hm-box { background: #131c2e; border: 2px solid; border-radius: 16px; padding: 16px 20px; min-width: 0; }
  .hm-box h3 { margin: 0 0 8px; font-size: 21px; }
  .hm-top { background: #162032; border: 3px solid #38bdf8; padding: 14px 24px; }
  .hm-top h2 { margin: 0; font-size: 26px; color: #ffffff; }
  .hm-top p { margin: 4px 0 0; font-size: 15.5px; color: #e0f2fe; }
  .hm-note { margin: 0 0 12px; font-size: 14.5px; color: #fef08a; }
  .hm-jobs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
  .hm-job { background: #1e293b; border: 2px solid; border-radius: 14px; padding: 10px 12px 12px; display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .hm-job-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .hm-job-head img { width: 30px; height: 30px; }
  .hm-job-head > b { font-size: 21px; color: #ffffff; }
  .hm-cnt { color: #0b1120; font-weight: 900; font-size: 17px; border-radius: 8px; padding: 0 10px; line-height: 28px; }
  .hm-off { font-size: 13px; font-weight: bold; color: #ffffff; background: #4c1d95; border: 2px solid #c084fc; border-radius: 6px; padding: 1px 10px; }
  .hm-job-body { display: grid; grid-template-columns: minmax(118px, 0.55fr) 1fr; gap: 10px; flex: 1; }
  .hm-kibos { background: #0f172a; border: 1px solid #475569; border-radius: 12px; padding: 8px 6px; display: flex; align-items: center; justify-content: center; gap: 4px; }
  .hm-kb { flex: 1; min-width: 0; text-align: center; }
  .hm-kb img { width: 100%; max-width: 92px; aspect-ratio: 1; object-fit: contain; display: block; margin: 0 auto; }
  .hm-kibos.n1 .hm-kb img { max-width: 120px; }
  .hm-kb b { display: block; font-size: 14px; color: #ffffff; }
  .hm-kibos-none { flex-direction: column; border-width: 2px; font-size: 14px; }
  .hm-kibos-none img { width: 64px; height: 64px; }
  .hm-skills { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  .hm-sk { display: flex; gap: 8px; align-items: center; border: 2px solid; border-radius: 12px; padding: 7px 9px; }
  .hm-sk > img { width: 38px; height: 38px; flex-shrink: 0; object-fit: contain; }
  .hm-sk-top { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .hm-sk-top b { font-size: 15px; color: #ffffff; }
  .hm-tag { color: #0b1120; font-size: 12.5px; font-weight: bold; border-radius: 6px; padding: 0 6px; line-height: 20px; }
  .hm-sk-desc { font-size: 13.5px; color: #f1f5f9; margin-top: 2px; }
  .hm-pick { margin: auto 0 0; font-size: 14px; color: #ffffff; }
  .hm-ranch { display: grid; grid-template-columns: 1.05fr 1fr; gap: 16px; }
  .hm-ranch-left { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .hm-sub { background: #1e293b; border: 2px solid #64748b; border-radius: 14px; padding: 10px 16px; min-width: 0; }
  .hm-sub-title { display: block; font-size: 16.5px; margin-bottom: 6px; }
  .hm-bar { display: grid; grid-template-columns: 60px 1fr; align-items: center; gap: 10px; margin: 6px 0; font-size: 16px; font-weight: bold; }
  .hm-track { height: 32px; }
  .hm-fill { height: 100%; box-sizing: border-box; border: 2px solid; border-radius: 10px; display: flex; align-items: center; justify-content: flex-end; padding-right: 12px; font-size: 15px; white-space: nowrap; }
  .hm-tips { margin: 0; padding-left: 18px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2px 18px; font-size: 14px; color: #ffffff; }
  .hm-ranch-right { min-width: 0; }
  .hm-pets { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
  .hm-pet { background: #1e293b; border: 2px solid #eab308; border-radius: 14px; padding: 10px 8px; text-align: center; }
  .hm-pet-img { background: #0f172a; border: 2px solid #64748b; border-radius: 12px; padding: 4px; }
  .hm-pet-img img { width: 100%; aspect-ratio: 1; object-fit: contain; display: block; }
  .hm-pet b { display: block; margin-top: 6px; font-size: 17px; color: #ffffff; }
  .hm-pet span { font-size: 13.5px; color: #fef08a; }
  .hm-row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
  .hm-farm { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .hm-farm .hm-sub { border-width: 1px; }
  .hm-lines { margin: 0; padding: 0; list-style: none; font-size: 14.5px; color: #ffffff; line-height: 2; }
  .hm-tiers { display: flex; flex-direction: column; gap: 8px; }
  /* 顏色寫在 JS 的實心標籤（--hc）：深色版＝彩色底深字；明亮版＝同色系淡底＋加深的同色字 */
  .hm-cnt, .hm-tag, .hm-tier b { background: var(--hc); }
  html[data-theme="light"] .hm-cnt, html[data-theme="light"] .hm-tag, html[data-theme="light"] .hm-tier b { background: color-mix(in srgb, var(--hc) 20%, white); color: color-mix(in srgb, var(--hc) 55%, black); }
  .hm-tier { display: grid; grid-template-columns: 82px 1fr; gap: 12px; align-items: center; background: #1e293b; border: 2px solid; border-radius: 10px; padding: 7px 10px; font-size: 14.5px; color: #ffffff; }
  .hm-tier b { color: #0b1120; text-align: center; border-radius: 8px; padding: 4px 0; font-size: 14.5px; }
  @media (max-width: 1180px) { .hm-jobs { grid-template-columns: repeat(2, minmax(0, 1fr)); } .hm-ranch, .hm-row2 { grid-template-columns: 1fr; } }
  @media (max-width: 720px) {
    .hm-jobs, .hm-farm, .hm-tips { grid-template-columns: 1fr; }
    .hm-pets { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .hm-box { padding: 12px; } .hm-top h2 { font-size: 20px; } .hm-box h3 { font-size: 18px; }
  }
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
  .to-top { position: fixed; right: 18px; bottom: 28px; width: 46px; height: 46px; border-radius: 50%; border: 1px solid rgba(56,189,248,0.55); background: rgba(30,41,59,0.55); color: #e0f2fe; font-size: 20px; line-height: 1; cursor: pointer; z-index: 50; backdrop-filter: blur(4px); box-shadow: 0 4px 14px rgba(0,0,0,0.35); opacity: 0; visibility: hidden; transform: translateY(8px); transition: opacity .2s, transform .2s, visibility .2s, background .15s; }
  .to-top.show { opacity: 1; visibility: visible; transform: none; }
  .to-top:hover { background: rgba(56,189,248,0.35); }
  @media (max-width: 600px) { .to-top { right: 12px; bottom: 18px; width: 42px; height: 42px; } }

  /* 亮暗切換按鈕：固定在畫面右上角 */
  .theme-toggle { margin-left: auto; flex-shrink: 0; width: 42px; height: 42px; border-radius: 50%; border: 1px solid var(--border); background: var(--card); color: var(--gold); cursor: pointer; display: flex; align-items: center; justify-content: center; box-shadow: 0 3px 10px rgba(0,0,0,0.3); transition: border-color .15s, transform .15s; }
  .theme-toggle:hover { border-color: var(--accent); transform: scale(1.06); }
  .theme-toggle svg { width: 22px; height: 22px; }
  .theme-toggle .ic-moon { display: none; }
  html[data-theme="light"] .theme-toggle .ic-sun { display: none; }
  html[data-theme="light"] .theme-toggle .ic-moon { display: block; }

  /* 角色圖鑑、靈子圖鑑 */
  .cx-bar { display: flex; flex-direction: column; gap: 8px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; margin-bottom: 14px; }
  .cx-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .cx-row > .cx-lbl { font-size: 13px; color: var(--muted); font-weight: 700; min-width: 52px; }
  .cx-row .btn { padding: 5px 11px; font-size: 13px; display: inline-flex; align-items: center; gap: 5px; }
  .cx-row .btn img { width: 17px; height: 17px; border-radius: 50%; }
  .cx-row .btn.active { background: var(--accent); color: var(--bg); border-color: var(--accent); }
  .cx-search { padding: 7px 12px; border-radius: 8px; border: 1px solid var(--border); background: var(--bg); color: var(--text); font-size: 14px; width: 220px; }
  .cx-count { font-size: 13px; color: var(--muted); margin: 0 0 10px 2px; }
  .cx-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
  .cx-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; cursor: pointer; transition: transform .15s, border-color .15s, box-shadow .15s; display: flex; flex-direction: column; }
  .cx-card:hover { transform: translateY(-3px); border-color: var(--accent); box-shadow: 0 6px 16px rgba(0,0,0,0.3); }
  .cx-card .cx-img { position: relative; aspect-ratio: 1 / 1; background: linear-gradient(180deg, var(--card2), var(--card)); display: flex; align-items: center; justify-content: center; }
  .cx-card .cx-img img.pic { width: 100%; height: 100%; object-fit: cover; }
  .cx-card.r5 .cx-img { background: linear-gradient(180deg, rgba(245,158,11,0.28), var(--card)); }
  .cx-card.r4 .cx-img { background: linear-gradient(180deg, rgba(168,85,247,0.26), var(--card)); }
  .cx-card.r3 .cx-img { background: linear-gradient(180deg, rgba(59,130,246,0.24), var(--card)); }
  .cx-elems { position: absolute; top: 6px; left: 6px; display: flex; flex-direction: column; gap: 3px; }
  .cx-elems img { width: 22px; height: 22px; border-radius: 50%; box-shadow: 0 1px 4px rgba(0,0,0,0.45); }
  .cx-rar { position: absolute; top: 6px; right: 6px; font-size: 11px; font-weight: 800; padding: 1px 7px; border-radius: 6px; letter-spacing: .5px; }
  .cx-rar.r5 { background: #b45309; color: #fef3c7; }
  .cx-rar.r4 { background: #7e22ce; color: #f3e8ff; }
  .cx-rar.r3 { background: #1d4ed8; color: #dbeafe; }
  .cx-lim { position: absolute; top: 6px; left: 6px; font-size: 11px; font-weight: 800; padding: 1px 7px; border-radius: 6px; background: #dc2626; color: #fef2f2; }
  .cx-elems ~ .cx-lim { left: auto; right: 6px; }
  .cx-group { grid-column: 1 / -1; font-size: 16px; font-weight: 800; padding-left: 10px; border-left: 4px solid var(--gold); margin-top: 6px; }
  .cx-info { padding: 8px 10px 10px; text-align: center; }
  .cx-name { font-weight: bold; font-size: 15px; }
  .cx-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .cx-stars { color: var(--gold); font-size: 12px; letter-spacing: 1px; }

  .modal-box.cx-modal { max-width: 980px; width: 96vw; }
  .cx-head { display: flex; gap: 18px; align-items: flex-start; flex-wrap: wrap; margin-bottom: 14px; }
  .cx-head-img { flex: 0 0 auto; width: 220px; border-radius: 12px; overflow: hidden; background: linear-gradient(180deg, var(--card2), var(--bg)); border: 1px solid var(--border); }
  .cx-head-img img { width: 100%; display: block; }
  .cx-head-main { flex: 1 1 320px; min-width: 0; }
  .cx-title { font-size: 26px; font-weight: 900; margin: 2px 0 6px; }
  .cx-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .cx-tag { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; padding: 3px 10px; border-radius: 999px; background: var(--card2); border: 1px solid var(--border); }
  .cx-tag img { width: 16px; height: 16px; border-radius: 50%; }
  .cx-facts { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 8px; margin-bottom: 10px; }
  .cx-fact { background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 7px 10px; }
  .cx-fact .k { font-size: 11.5px; color: var(--muted); }
  .cx-fact .v { font-size: 14px; font-weight: 700; margin-top: 2px; }
  .cx-intro { font-size: 14px; line-height: 1.75; color: var(--text); opacity: .9; }
  .cx-sec { font-size: 16px; font-weight: 800; margin: 18px 0 8px; padding-left: 10px; border-left: 4px solid var(--gold); }
  /* 技能分頁：一次看一個技能，等級按鈕就在說明正上方，切換都不用捲動 */
  .cx-sk-tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 14px 0 8px; }
  .cx-sk-tab { display: flex; flex-direction: column; align-items: flex-start; gap: 1px; padding: 6px 12px; border-radius: 10px; border: 1px solid var(--border); background: var(--bg); color: var(--text); cursor: pointer; font: inherit; text-align: left; }
  .cx-sk-tab small { font-size: 11.5px; font-weight: 800; color: var(--gold); }
  .cx-sk-tab b { font-size: 14px; }
  .cx-sk-tab.active { border-color: var(--gold); box-shadow: inset 0 0 0 1px var(--gold); background: rgba(245,158,11,0.12); }
  .cx-lv { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; margin-bottom: 8px; }
  .cx-lv > span { font-weight: 800; font-size: 13.5px; margin-right: 4px; }
  .cx-lv .btn { min-width: 40px; padding: 3px 5px; justify-content: center; font-size: 13px; }
  .cx-lv .btn.active { background: var(--gold); color: var(--bg); border-color: var(--gold); }
  .cx-soul-lv input[type=range] { flex: 1 1 160px; accent-color: var(--gold); }
  .cx-soul-lv b { min-width: 56px; text-align: right; color: var(--gold); }
  .cx-skill { background: var(--bg); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; }
  .cx-skill-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }
  .cx-skill-type { font-size: 12px; font-weight: 800; padding: 2px 9px; border-radius: 6px; background: rgba(245,158,11,0.16); color: var(--gold); border: 1px solid rgba(245,158,11,0.35); }
  .cx-skill-name { font-size: 16px; font-weight: 800; }
  .cx-skill-meta { margin-left: auto; font-size: 12px; color: var(--muted); }
  .cx-desc { font-size: 13.5px; line-height: 1.8; }
  .cx-desc b.num { color: var(--gold); }
  .cx-flavor { font-size: 12.5px; color: var(--muted); font-style: italic; margin-top: 6px; }
  .cx-grade { display: flex; gap: 10px; background: var(--bg); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; margin-bottom: 8px; }
  .cx-grade .no { flex: 0 0 auto; width: 30px; height: 30px; border-radius: 50%; background: rgba(245,158,11,0.16); color: var(--gold); font-weight: 900; display: flex; align-items: center; justify-content: center; }
  .cx-grade .t { font-weight: 800; margin-bottom: 3px; }
  .cx-grade .d { font-size: 13.5px; line-height: 1.7; white-space: pre-line; }
  .cx-stat-tbl { width: 100%; border-collapse: collapse; font-size: 14px; margin-bottom: 6px; }
  .cx-stat-tbl th, .cx-stat-tbl td { padding: 7px 10px; border-bottom: 1px solid var(--border); text-align: left; }
  .cx-stat-tbl th { color: var(--muted); font-size: 12.5px; font-weight: 700; }
  .cx-stat-tbl td.n { font-weight: 800; text-align: right; }
  .cx-stat-tbl th.n { text-align: right; }
  .cx-stat-note { color: var(--muted); font-size: 13px; line-height: 1.7; }
  .cx-star-btns { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
  .cx-star-btns .btn.active { background: var(--gold); color: var(--bg); border-color: var(--gold); }
  @media (max-width: 600px) { .cx-head-img { width: 100%; max-width: 140px; margin: 0 auto; } .cx-grid { grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); } }
  /* 角色養成工具試算 */
  .pl-group { display: grid; grid-template-columns: 46px minmax(0, 1fr); gap: 10px; align-items: center; }
  .pl-group > b { text-align: center; padding: 4px 0; border-radius: 8px; font-size: 14px; font-weight: 900; }
  .pl-group.r5 > b { background: rgba(245,158,11,0.18); color: #fbbf24; }
  .pl-group.r4 > b { background: rgba(168,85,247,0.2); color: #d8b4fe; }
  .pl-heroes { display: flex; flex-wrap: wrap; gap: 8px; }
  .pl-hero { width: 66px; padding: 4px 2px 5px; border-radius: 12px; border: 2px solid transparent; background: none; color: var(--text); font-size: 12px; font-weight: 700; cursor: pointer; text-align: center; font-family: inherit; position: relative; }
  .pl-hero img { display: block; width: 52px; height: 52px; margin: 0 auto 3px; border-radius: 50%; object-fit: cover; background: var(--card2); border: 2px solid var(--border); }
  .pl-hero i { position: absolute; top: 0; right: 0; padding: 1px 5px; border-radius: 7px; background: var(--gold); color: var(--bg); font-style: normal; font-size: 11px; font-weight: 800; }
  .pl-hero:hover img { border-color: var(--gold); }
  .pl-hero.active { border-color: var(--gold); background: rgba(245,158,11,0.12); }
  .pl-hero.active img { border-color: var(--gold); }
  .pl-set { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 8px 28px; margin: 0 0 10px; padding: 10px 16px; background: var(--card); border: 1px solid var(--border); border-radius: 12px; }
  .pl-top { display: grid; grid-template-columns: 170px minmax(0, 1fr); gap: 16px; align-items: center; margin: 12px 0; }
  .pl-pic { text-align: center; }
  .pl-pic img { display: block; width: 100%; height: 146px; object-fit: contain; }
  .pl-pic b { font-size: 16px; font-weight: 900; }
  .pl-row { display: grid; grid-template-columns: 64px minmax(0, 1fr) auto; gap: 10px; align-items: center; min-height: 32px; }
  .pl-row > span { font-size: 14px; font-weight: 800; }
  .pl-row > b { min-width: 92px; text-align: right; color: var(--gold); font-size: 15px; }
  .pl-slide { position: relative; height: 30px; cursor: pointer; touch-action: pan-y; user-select: none; }
  .pl-slide::before { content: ""; position: absolute; left: 11px; right: 11px; top: 12px; height: 6px; border-radius: 3px; background: linear-gradient(90deg, var(--border) var(--a), var(--gold) var(--a) var(--b), var(--border) var(--b)); pointer-events: none; }
  .pl-slide input { position: absolute; inset: 0; width: 100%; height: 30px; margin: 0; background: none; -webkit-appearance: none; appearance: none; pointer-events: none; }
  .pl-slide input::-webkit-slider-thumb { -webkit-appearance: none; width: 22px; height: 22px; box-sizing: border-box; border-radius: 50%; background: var(--gold); border: 3px solid var(--card); box-shadow: 0 0 0 1px var(--gold); }
  .pl-slide input::-moz-range-thumb { width: 22px; height: 22px; box-sizing: border-box; border-radius: 50%; background: var(--gold); border: 3px solid var(--card); box-shadow: 0 0 0 1px var(--gold); }
  .pl-seg { display: flex; flex-wrap: wrap; gap: 6px; }
  .pl-seg .btn { padding: 5px 12px; font-size: 13px; }
  .pl-seg .btn.active { background: var(--gold); color: var(--bg); border-color: var(--gold); }
  .pl-warn { font-size: 13px; font-weight: 700; color: #f87171; line-height: 1.7; margin: 0 0 10px; }
  .pl-warn:empty { display: none; }
  .pl-sum { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
  .pl-tile { background: var(--card); border: 1px solid var(--border); border-top: 4px solid var(--gold); border-radius: 12px; padding: 10px 14px; }
  .pl-tile small { display: block; font-size: 12.5px; color: var(--muted); font-weight: 700; }
  .pl-tile b { font-size: 25px; font-weight: 900; }
  .pl-cols { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .pl-runs { display: flex; flex-direction: column; gap: 9px; }
  .pl-run { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 11px 14px; }
  .pl-run-top { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
  .pl-run-top b { font-size: 15.5px; font-weight: 800; }
  .pl-run-top small { font-size: 12px; color: var(--muted); }
  .pl-run-top em { margin-left: auto; font-style: normal; font-weight: 900; font-size: 16px; color: var(--gold); }
  .pl-bar { height: 7px; border-radius: 4px; background: var(--card2); overflow: hidden; margin: 7px 0 8px; }
  .pl-bar i { display: block; height: 100%; border-radius: 4px; background: var(--gold); }
  .pl-drops { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12.5px; color: var(--muted); align-items: center; }
  .pl-drops span { display: inline-flex; align-items: center; gap: 3px; }
  .pl-drops img { width: 22px; height: 22px; }
  .pl-mats { display: grid; grid-template-columns: repeat(auto-fill, minmax(142px, 1fr)); gap: 8px; }
  .pl-mat { display: grid; grid-template-columns: 42px minmax(0, 1fr); gap: 8px; align-items: center; background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 6px 8px; }
  .pl-mat img { width: 42px; height: 42px; }
  .pl-mat strong { display: block; font-size: 13px; line-height: 1.3; }
  .pl-mat b { color: var(--gold); font-size: 15px; }
  .pl-note { font-size: 13px; color: var(--muted); line-height: 1.75; margin: 0 0 9px; }
  @media (max-width: 900px) { .pl-cols { grid-template-columns: 1fr; } }
  @media (max-width: 600px) {
    .pl-heroes { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; } .pl-hero { flex: 0 0 66px; }
    .pl-set { grid-template-columns: 1fr; gap: 4px; padding: 8px 12px; } .pl-top { grid-template-columns: 1fr; gap: 6px; } .pl-pic img { height: 120px; } .pl-row > b { min-width: 78px; font-size: 14px; }
    .pl-sum { grid-template-columns: 1fr 1fr; } .pl-tile b { font-size: 21px; }
  }
  /* 橫幅（只在首頁分頁）：比例固定，任何寬度都露出四位角色的臉。
     標題壓在圖上，兩種模式都要白字深影，所以用 white／hsl()，不讓產生程式轉成明亮版顏色 */
  .hero-banner { position: relative; margin: -20px -20px 0; }
  .hero-banner img { display: block; width: 100%; aspect-ratio: 1920 / 700; object-fit: cover; object-position: 50% 11%; }
  .hero-banner::before { content: ""; position: absolute; inset: 0; background: linear-gradient(to top right, hsl(257 54% 10% / .62), transparent 38%); }
  .hero-banner::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 12%; background: linear-gradient(to top, var(--bg), transparent); }
  .hero-title { position: absolute; z-index: 1; left: calc(2% + 20px); bottom: 14%; color: white; text-shadow: 0 2px 10px hsl(257 54% 10% / .75); }
  .hero-title em { display: block; margin-bottom: 6px; font: 700 clamp(20px, 2.1vw, 38px)/1.3 Georgia, "Times New Roman", serif; letter-spacing: .02em; }
  .hero-title b { display: block; margin-left: -.5em; font-size: clamp(25px, 3.3vw, 60px); line-height: 1.3; letter-spacing: .04em; }
  .hero-title span { font-size: clamp(13px, 1.05vw, 19px); font-weight: 700; }
  body:has(.main-tab[data-section="start"]:not(.active)) .hero-banner, body:has(.main-tab[data-section="start"].active) h1 { display: none; }
  .st-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
  .st-card { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 116px; padding: 14px 16px 14px 20px; border-radius: 14px; border: 1px solid var(--border); background: linear-gradient(100deg, var(--card) 45%, var(--card2)); color: var(--text); font: inherit; text-align: left; text-decoration: none; cursor: pointer; overflow: hidden; transition: transform .15s, border-color .15s, box-shadow .15s; }
  .st-card:hover { transform: translateY(-3px); border-color: var(--accent); box-shadow: 0 6px 16px rgba(0,0,0,0.3); }
  .st-card b { display: block; font-size: 19px; margin-bottom: 5px; }
  .st-card small { display: block; color: var(--muted); font-size: 13.5px; line-height: 1.55; }
  .st-art { flex: 0 0 auto; display: flex; }
  .st-art img { width: 78px; height: 78px; object-fit: contain; }
  .st-art img + img { margin-left: -14px; }
  .st-art.round img { border-radius: 50%; background: var(--card2); border: 2px solid var(--border); object-fit: cover; }
  .st-art.gap img { width: 56px; height: 56px; }
  .st-art.gap img + img { margin-left: 4px; }
  .st-art.wide img { width: 190px; height: 116px; margin: -14px -16px -14px 0; object-fit: cover; mask: linear-gradient(to right, transparent, black 45%); }
  .st-head { display: flex; align-items: center; justify-content: space-between; margin: 28px 0 12px; }
  .st-head .cx-sec { margin: 0; font-size: 19px; }
  .st-head small { margin-left: 10px; color: var(--muted); font-size: 12.5px; font-weight: 400; }
  .st-head a.btn { text-decoration: none; }
  /* 消息卡片：官方圖完整露出，標題壓在下緣；固定只佔一排，畫面窄時左右滑。
     文字壓在圖上，兩種模式都要白字，所以用 white／hsl() */
  .st-news { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(230px, 1fr); gap: 12px; overflow-x: auto; scrollbar-width: thin; }
  .st-news > p { margin: 0; color: var(--muted); font-size: 14px; }
  .nw-card { position: relative; aspect-ratio: 16 / 9; border-radius: 12px; overflow: hidden; background: var(--card2); color: white; text-decoration: none; }
  .nw-card img { display: block; width: 100%; height: 100%; object-fit: cover; transition: transform .25s; }
  .nw-card:hover img { transform: scale(1.05); }
  .nw-card div { position: absolute; left: 0; right: 0; bottom: 0; padding: 30px 12px 9px; background: linear-gradient(to top, hsl(222 47% 8% / .92), hsl(222 47% 8% / .7) 55%, transparent); }
  .nw-card b { display: block; font-size: 14px; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .nw-card span { font-size: 12px; opacity: .85; }
  .nw-card i { margin-right: 7px; font-style: normal; font-weight: 800; }
  .st-heroes { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 10px; }
  .st-heroes .cx-name { font-size: 14px; }
  .st-heroes .cx-info { padding: 6px 4px 8px; }
  .st-heroes .cx-elems img { width: 18px; height: 18px; }
  @media (max-width: 1100px) { .st-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .st-heroes { grid-template-columns: repeat(8, minmax(0, 1fr)); } }
  .site-foot { margin: 28px 0 4px; text-align: center; color: var(--muted); font-size: 12px; }
  @media (max-width: 600px) {
    .hero-banner img { aspect-ratio: 16 / 9; }
    .hero-banner::before { display: none; }
    .st-grid { grid-template-columns: minmax(0, 1fr); gap: 10px; }
    .st-card { min-height: 88px; padding: 10px 12px 10px 16px; }
    .st-card b { font-size: 17px; }
    .st-art img { width: 58px; height: 58px; }
    .st-art.gap img { width: 38px; height: 38px; }
    .st-art.wide img { width: 130px; height: 88px; margin: -10px -12px -10px 0; }
    .st-heroes { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
    .hero-title { position: static; padding: 6px 28px 8px; color: var(--text); text-shadow: none; }
  }
</style>
<script>
  // 在畫面繪製前套用上次選的模式，避免閃一下深色；沒選過就是深色
  document.documentElement.dataset.theme = localStorage.getItem("theme") === "light" ? "light" : "dark";
</script>
</head>
<body>
<div class="hero-banner">
  <img src="assets/banner/kv.jpg" alt="塗山小玉、男女主角與源千代">
  <div class="hero-title"><b>《藍色星原：旅謠》</b><em lang="en">Azur Promilia</em><span>圖鑑與養成攻略</span></div>
</div>
<div class="wrap">
  <h1><b>《藍色星原：旅謠》</b><em lang="en">Azur Promilia</em><span>圖鑑與養成攻略</span></h1>

  <!-- 分頁列＋奇波搜尋列：捲動時固定在畫面最上方，隨時可以換分頁 -->
  <div class="top-bar">
  <div class="main-tabs">
    <button class="main-tab" data-section="start">🏠 首頁</button>
    <button class="main-tab" data-section="pokedex">📖 奇波圖鑑</button>
    <button class="main-tab" data-section="heroes">🎭 角色圖鑑</button>
    <button class="main-tab" data-section="souls">🃏 靈子圖鑑</button>
    <button class="main-tab" data-section="planner">🧮 角色養成工具試算</button>
    <button class="main-tab" data-section="teams">👥 角色配隊</button>
    <button class="main-tab" data-section="equip">⚔️ 裝備圖鑑</button>
    <button class="main-tab" data-section="home">🏡 家園放置推薦</button>
    <button class="main-tab" data-section="elem">⚡ 屬性相剋</button>
    <a class="main-tab-link" href="map/">🗺️ 互動地圖</a>
    <button class="theme-toggle" id="themeToggle" type="button" title="切換明亮／黑夜模式" aria-label="切換明亮／黑夜模式">
      <svg class="ic-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>
      <svg class="ic-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11z"/></svg>
    </button>
  </div>

  <div class="controls" id="controlsBar">
    <input id="search" type="text" placeholder="搜尋奇波名稱、編號或屬性..." />
    <div id="pokedexFilters" style="display:flex;flex-wrap:wrap;gap:8px;">
      <button class="btn active" data-filter="all">全部 (81)</button>
      <button class="btn" data-filter="hatch">🥚 孵蛋獲得</button>
      <button class="btn" data-filter="bond">💖 好感度6取得</button>
      <button class="btn" data-filter="story">📖 主線贈送</button>
    </div>
    <div class="stats" id="stats"></div>
    <div id="pokedexElemFilters" style="display:flex;flex-wrap:wrap;gap:6px;width:100%;margin-top:2px;align-items:center;"></div>
  </div>
  </div>

  <div class="chain-list" id="list"></div>
  <div class="site-foot">遊戲圖片版權屬於《藍色星原：旅謠》官方，本站為玩家自製攻略。</div>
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
const HEROES = __HEROES__;
const HERO_STATS = __HERO_STATS__;
const SOULS = __SOULS__;
const PLANNER = __PLANNER__;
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
  if (e.target.id === "kiboModal") closeCxModal();  // 同時拿掉角色／靈子彈窗的寬版樣式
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
let section = "start";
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
let teamHeroLv = 100;
const TEAM_LV_INFO = { 60: "星識 30 以上｜臨階 V", 70: "星識 40 以上｜臨階 VI", 80: "星識 50 以上｜臨階 VII", 90: "星識 60 以上｜臨階 VIII", 100: "星識 70 以上｜臨階 XII" };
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
    ${[60, 70, 80, 90, 100].map(lv => `<button class="btn${teamHeroLv === lv ? " active" : ""}" data-tm-lv="${lv}">Lv${lv}</button>`).join("")}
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
        if (el) window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - document.querySelector(".main-tabs").getBoundingClientRect().height - 18, behavior: "smooth" });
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
      edgesSvg += `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" style="stroke:rgba(148,163,184,0.16);stroke-width:1.5" />`;
    }
    const drawArrow = (from, to, color, dashed) => {
      const p1 = pos[from], p2 = pos[to];
      const dx = p2.x - p1.x, dy = p2.y - p1.y;
      const dist = Math.hypot(dx, dy);
      const sx = p1.x + (dx / dist) * 30, sy = p1.y + (dy / dist) * 30;
      const ex = p2.x - (dx / dist) * 33, ey = p2.y - (dy / dist) * 33;
      const marker = color === "#22c55e" ? "url(#arrGreen)" : "url(#arrRed)";
      return `<line x1="${sx.toFixed(1)}" y1="${sy.toFixed(1)}" x2="${ex.toFixed(1)}" y2="${ey.toFixed(1)}" style="stroke:${color};stroke-width:3" ${dashed ? 'stroke-dasharray="6,4"' : ""} marker-end="${marker}" />`;
    };
    cur.strong.forEach(t => { edgesSvg += drawArrow(selectedElem, t, "#22c55e", false); });
    cur.weak.forEach(s => { edgesSvg += drawArrow(s, selectedElem, "#ef4444", true); });
  } else {
    for (let i = 0; i < 7; i++) {
      const a = pos[RING_ELEMS[i]], b = pos[RING_ELEMS[(i + 1) % 7]];
      edgesSvg += `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" style="stroke:rgba(148,163,184,0.14);stroke-width:1.5" />`;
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
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="26" style="fill:#1e293b;stroke:${stroke};stroke-width:${sw}" />
        ${ic ? `<image href="${ic}" x="${(p.x - 16).toFixed(1)}" y="${(p.y - 19).toFixed(1)}" width="32" height="32" />` : ""}
        <text x="${p.x.toFixed(1)}" y="${(p.y + 22).toFixed(1)}" text-anchor="middle" style="fill:#f8fafc" font-size="12" font-weight="bold">${e}</text>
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
                <path d="M 0 1 L 10 5 L 0 9 z" style="fill:#22c55e" />
              </marker>
              <marker id="arrRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" style="fill:#ef4444" />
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

// ---- 家園放置：照「50 等家園畢業配置圖」的版面，用網頁排版（會跟著明亮／黑夜模式換色）----
const HOME_ORDER = ["採礦", "照料", "耕種", "元素", "澆水", "伐木", "手工", "燃火", "鍛造"];
const HOME_JOB_COLOR = { "採礦": "#fbbf24", "照料": "#f472b6", "耕種": "#34d399", "元素": "#c084fc", "澆水": "#22d3ee", "伐木": "#4ade80", "手工": "#a78bfa", "燃火": "#fb923c", "鍛造": "#60a5fa" };
// 技能等級 → [框線色, 底色, 標籤]
const HOME_SKILL_LV = { 3: ["#eab308", "#1f1a0a", "金技能"], 2: ["#a855f7", "#1e1030", "紫技能"], 1: ["#38bdf8", "#0c1f33", "備選"] };
const HOME_RANCH = [["森境鹿", 500209, "靈獸之角 / 軟絨"], ["加杜", 500134, "靈角 / 軟絨 / 醇奶"], ["炎灼角羊", 500039, "高價角絨素材"], ["風翼獅鷲", 500056, "產蛋＋高價素材"]];
const HOME_TIPS = [
  "每日看板優先挑「弗利斯城邦」→ 解鎖靈角擺飾、軟絨圍巾",
  "建築減法：製革/紡織各留1座，煉金台拆掉",
  "領蛋跳動畫：人在家園外點家園中樞領取，一鍵跳過動畫",
  "防罷工：千萬不要在家園裡下線（先傳回大地圖）",
  "清單排序：礦場/林果園/祭壇收起重放，手動加工台會置頂",
  "牧場內記得派照料奇波提升產出效率",
];
const HOME_CROPS = ["T0 金麥(買滿250)：1星做波波餅養全場", "T1 新月薯(馬鈴薯) ＋ 派派種子", "T2 紅茄(100) ＋ 狼椒(100)", "T3 玉米(150) ＋ 高麗菜(每日約30顆)", "• 雲綿/月麻不必種；栗栗花果樹要買", "• 白天丟1星進小屋，睡前丟高星過夜", "• 每週找呱呱買便宜的白糖和鹽備用"];
const HOME_COOK = ["• 餵食唯一：小份波波餅（金麥養全場）", "• 賣錢①：暖洋洋燉菜（最高性價比）", "• 賣錢②：金麥腿扒千層（與燉菜佔6成）", "• 賣錢③：珍珠薯泥（消耗醇厚的奶）", "• 餘料消化：跑得快/新月燉肉/金麥麵包", "• 加工首選：【金】旋轉小馬音樂盒", "• 避坑彩蛋：璐璐卡愛心藥膳(飽食反降)"];
const HOME_TIERS = [
  ["S 必買", "原初水滴、幻彩星結卡(必出特殊)、織造圖譜、追憶絲緒", "#ef4444"],
  ["A 換滿", "角色好感禮物(好感6送專屬奇波)、星語果、潛能訓練補給", "#f97316"],
  ["B 依需", "角色/武器養成材料(50等全買約500萬，55等再+200萬)", "#3b82f6"],
  ["C 餘裕", "奇波蛋(性價比低，有餘裕再買)；珍貴記憶可做滿抽", "#64748b"],
  ["避 坑", "家園圖騰每種買1個擺著就好！升10級才+2%屬傷極耗幣", "#eab308"],
];

function homeJobCard(h) {
  const col = HOME_JOB_COLOR[h.cat];
  const n = (h.count.match(/\d+/) || [""])[0];
  const kibos = h.kiboInfo || [];
  const left = kibos.length
    ? `<div class="hm-kibos n${Math.min(kibos.length, 3)}">${kibos.slice(0, 3).map(k => `<div class="hm-kb"><img src="assets/home/kibo/tex_icon_pet_${k.id}.png" alt="${k.name}" loading="lazy" /><b>${k.name}</b></div>`).join("")}</div>`
    : `<div class="hm-kibos hm-kibos-none" style="border-color:${col}"><img src="${h.icon}" alt="" /><span style="color:#fef08a">優先選「${h.cat}」</span><span>等級最高奇波</span></div>`;
  const skills = h.skills.map(sk => {
    const [sc, sbg, tag] = HOME_SKILL_LV[Math.min(sk.lv || 3, 3)];
    return `<div class="hm-sk" style="border-color:${sc};background:${sbg}">
        <img src="${sk.img || ""}" alt="" loading="lazy" />
        <div><div class="hm-sk-top"><span class="hm-tag" style="--hc:${sc}">${tag}</span><b>${sk.name}</b></div><div class="hm-sk-desc">${sk.desc || ""}</div></div>
      </div>`;
  }).join("");
  return `<div class="hm-job" style="border-color:${col}">
      <div class="hm-job-head"><img src="${h.icon}" alt="" /><b>${h.cat}</b><span class="hm-cnt" style="--hc:${col}">×${n}</span>${h.offDuty ? '<span class="hm-off">平時不上場</span>' : ""}</div>
      <div class="hm-job-body">${left}<div class="hm-skills">${skills}${h.skills.length === 1 ? `<p class="hm-pick">• ${h.pick}</p>` : ""}</div></div>
    </div>`;
}

function renderHomePage(list) {
  const byCat = Object.fromEntries(HOME_GUIDE.map(h => [h.cat, h]));
  const sec = document.createElement("section");
  sec.className = "hm";
  sec.innerHTML = `
    <div class="hm-box hm-top">
      <h2>《藍色星原：旅謠》50等家園畢業視覺化配置圖</h2>
      <p>總計 20 隻打工奇波配置（優先推金技能 Lv3 / 紫技能 Lv2 備選）＋ 牧場防雷鐵則 ＋ 週入 1,000 萬生產線</p>
    </div>
    <div class="hm-box" style="border-color:#38bdf8">
      <h3 style="color:#38bdf8">一、打工奇波工位配置（總計 20 隻｜全部設定「精確派駐」）</h3>
      <p class="hm-note">• 工種評分 >= 50 即可上場、越高越好 ｜ 工作評分不受等級與進化影響 ｜ 優先選金技能（Lv3 金／Lv2 紫／Lv1 藍）</p>
      <div class="hm-jobs">${HOME_ORDER.filter(c => byCat[c]).map(c => homeJobCard(byCat[c])).join("")}</div>
    </div>
    <div class="hm-box" style="border-color:#f97316">
      <h3 style="color:#fb923c">二、牧場配置鐵則：絕對不要放「幼年體」！</h3>
      <div class="hm-ranch">
        <div class="hm-ranch-left">
          <div class="hm-sub">
            <b class="hm-sub-title" style="color:#ffffff">每日單隻產量對比（放錯幼年體直接少掉 1/3 產量！）</b>
            <div class="hm-bar"><span style="color:#fca5a5">幼年體</span><div class="hm-track"><div class="hm-fill" style="width:66.7%;background:#7f1d1d;border-color:#ef4444;color:#ffffff">80 個/天 (-33%)</div></div></div>
            <div class="hm-bar"><span style="color:#86efac">成年體</span><div class="hm-track"><div class="hm-fill" style="width:100%;background:#14532d;border-color:#22c55e;color:#ffffff">120 個/天 (推薦)</div></div></div>
          </div>
          <div class="hm-sub">
            <b class="hm-sub-title" style="color:#4ade80">必記操作與防雷技巧</b>
            <ul class="hm-tips">${HOME_TIPS.map(t => `<li>${t}</li>`).join("")}</ul>
          </div>
        </div>
        <div class="hm-ranch-right">
          <b class="hm-sub-title" style="color:#fde047">牧場空位首推賺錢主力（強化素材各×3，空位塞這 4 隻）</b>
          <div class="hm-pets">${HOME_RANCH.map(([nm, id, d]) => `<div class="hm-pet"><div class="hm-pet-img"><img src="assets/home/kibo/tex_icon_pet_${id}.png" alt="${nm}" loading="lazy" /></div><b>${nm}</b><span>${d}</span></div>`).join("")}</div>
        </div>
      </div>
    </div>
    <div class="hm-row2">
      <div class="hm-box" style="border-color:#eab308">
        <h3 style="color:#fde047">三、種田優先級 ＋ 料理「一吃三賣」與加工品變現</h3>
        <div class="hm-farm">
          <div class="hm-sub"><b class="hm-sub-title" style="color:#fde047">每日買滿全種（5 主力＋高麗菜）</b><ul class="hm-lines">${HOME_CROPS.map(t => `<li>${t}</li>`).join("")}</ul></div>
          <div class="hm-sub"><b class="hm-sub-title" style="color:#fbbf24">料理＆加工品（優先高品質，+35%賣）</b><ul class="hm-lines">${HOME_COOK.map(t => `<li>${t}</li>`).join("")}</ul></div>
        </div>
      </div>
      <div class="hm-box" style="border-color:#a855f7">
        <h3 style="color:#d8b4fe">四、每週家園商店兌換優先級（上限 1,000 萬）</h3>
        <div class="hm-tiers">${HOME_TIERS.map(([t, d, c]) => `<div class="hm-tier" style="border-color:${c}"><b style="--hc:${c}">${t}</b><span>${d}</span></div>`).join("")}</div>
      </div>
    </div>`;
  list.appendChild(sec);
  document.getElementById("stats").textContent = "50 等家園畢業配置（總計 20 隻打工奇波）";
}

function render() {
  const q = document.getElementById("search").value.trim().toLowerCase();
  const list = document.getElementById("list");
  list.innerHTML = "";
  list.classList.toggle("bond-grid", section === "pokedex" && filter === "bond");
  let totalKibos = 0, ownedKibos = 0;

  if (section === "start") {
    renderStartPage(list);
    return;
  }

  if (section === "teams") {
    renderTeamsPage(list);
    return;
  }

  if (section === "equip") {
    renderEquipPage(list);
    return;
  }

  if (section === "heroes") {
    renderHeroesPage(list);
    return;
  }

  if (section === "souls") {
    renderSoulsPage(list);
    return;
  }

  if (section === "planner") {
    renderPlannerPage(list);
    return;
  }

  if (section === "elem") {
    renderElemPage(list);
    return;
  }

  if (section === "home") {
    renderHomePage(list);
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
        <div class="bond-head"><span class="bond-char">💖 ${b.char}</span><span class="bond-lv">好感度 6</span></div>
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
        card.innerHTML = `<div class="chain-head"><span class="badge b-hatch">🥚 孵蛋獲得（所有閃耀奇波蛋有機率孵出）</span></div>`;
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
        <div class="chain-head"><span class="badge b-hatch">🥚 孵蛋獲得（${eg.note}）</span></div>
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
      if (meta.tags.includes("hatch")) head.innerHTML += `<span class="badge b-hatch">🥚 孵蛋獲得（${meta.egg}）</span>`;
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

// ===== 角色圖鑑、靈子圖鑑（資料來自遊戲設定表） =====
const ELEM_NAME = { 1: "火", 2: "風", 3: "地", 4: "木", 5: "冰", 6: "水", 7: "雷", 8: "光", 9: "暗" };
const PROFS = ["爆發", "破壞", "猛攻", "增幅", "賦予"];
const SOUL_RANK = { 5: "SSR", 4: "SR", 3: "R" };
const elemImg = id => ELEM_ICONS[ELEM_NAME[id]] ? `<img src="${ELEM_ICONS[ELEM_NAME[id]]}" alt="${ELEM_NAME[id]}" title="${ELEM_NAME[id]}屬性" />` : "";
// 技能說明範本的 {0}{1}… 換成該等級數值
const fillTpl = (tpl, vals) => tpl.replace(/\\{(\\d+)\\}/g, (_, i) => `<b class="num">${vals[+i] ?? ""}</b>`);
const heroFilter = { rarity: 0, elem: 0, prof: "", q: "" };
const soulFilter = { rarity: 0, prof: "", q: "" };

// 篩選列：每列一組按鈕，點同一顆再點一次不會取消（固定有「全部」）
function cxRow(label, items, cur, onPick) {
  const row = document.createElement("div");
  row.className = "cx-row";
  row.innerHTML = `<span class="cx-lbl">${label}</span>` + items.map(([v, html]) =>
    `<button class="btn${String(cur) === String(v) ? " active" : ""}" data-v="${v}">${html}</button>`).join("");
  row.querySelectorAll("[data-v]").forEach(b => { b.onclick = () => onPick(b.dataset.v); });
  return row;
}
function cxSearch(cur, onInput) {
  const row = document.createElement("div");
  row.className = "cx-row";
  row.innerHTML = `<span class="cx-lbl">名稱</span><input class="cx-search" type="text" placeholder="輸入名稱搜尋…" />`;
  const inp = row.querySelector("input");
  inp.value = cur;
  inp.oninput = () => onInput(inp.value.trim());
  return row;
}

const isLimited = x => PLANNER.limited.includes(x.id);
const limitedRank = x => isLimited(x) ? PLANNER.limited.indexOf(x.id) : PLANNER.limited.length;
const heroPic = id => `assets/hero_card/${id}.webp`;
const homeIcon = n => `assets/home/icon/tex_icon_hometalentitem_${n}.png`;
// 首頁功能入口：分頁代號（互動地圖是連結）、說明、圖片、圖片排法
const START_CARDS = [
  ["pokedex", `${CHAINS.flat().filter(x => x.type === "kibo").length} 隻奇波的進化、取得方式與技能`, [500001, 500258, 500313].map(id => `assets/pet/${id}.webp`), ""],
  ["heroes", `${HEROES.length} 名角色的技能倍率與星賜效果`, [101010, 104001, 101003].map(heroPic), "round"],
  ["souls", `${SOULS.length} 張靈子的屬性與效果，限定另外標示`, [10086, 10121, 10164].map(id => `assets/soul_card/${id}.webp`), "gap"],
  ["planner", "選好目標，算出要準備的素材與體力", ["c2", "c702", "c706"].map(k => `assets/mat/${k}.webp`), "gap"],
  ["teams", "各角色推薦的隊友、裝備與奇波", [101007, 101008, 104001].map(heroPic), "round"],
  ["equip", "套裝效果、各等級數值與品質比較", EQUIPMENT.sets.slice(0, 3).map(x => x.items[0].img), "gap"],
  ["home", "50 等家園要放哪些奇波、做哪些工作", ["harvest", "hatch", "mine"].map(n => homeIcon(n)), "gap"],
  ["elem", "查屬性剋制，選敵人就列出弱點", ["火", "水", "木"].map(e => ELEM_ICONS[e]), "gap"],
  ["map", "兩張地圖的奇波、寶箱、採集物與挑戰獎勵", ["map/tiles/2/1/1.webp"], "wide"],
];
// 官網消息：data/news.json 由 GitHub 定時更新，所以開網頁時才讀，不寫死在頁面裡
const NEWS_URL = "https://azurpromilia.jimi-global.com/home/news/";
const newsLoad = fetch("data/news.json").then(r => { if (!r.ok) throw new Error(`data/news.json ${r.status}`); return r.json(); });
function newsCard(n) {
  const el = (tag, text) => { const e = document.createElement(tag); e.textContent = text; return e; };
  const a = document.createElement("a"), img = document.createElement("img"), info = document.createElement("div");
  a.className = "nw-card"; a.href = `${NEWS_URL}detail/${n.id}`; a.target = "_blank"; a.rel = "noopener noreferrer";
  img.src = n.img; img.alt = ""; img.loading = "lazy"; img.referrerPolicy = "no-referrer";
  const meta = el("span", n.date);
  meta.prepend(el("i", n.type));
  info.append(el("b", n.title), meta);
  a.append(img, info);
  return a;
}
function fillNews(box, stamp) {
  newsLoad.then(news => {
    stamp.textContent = `更新到 ${news.items[0].date}`;
    box.replaceChildren(...news.items.map(newsCard));
  }).catch(e => {
    console.error(e);
    box.innerHTML = "<p>消息讀取失敗，請點右上角到官網查看。</p>";
  });
}
function renderStartPage(list) {
  const card = ([key, desc, imgs, cls]) => {
    const tab = document.querySelector(key === "map" ? ".main-tab-link" : `.main-tab[data-section="${key}"]`);
    const body = `<span><b>${tab.textContent.trim().split(" ").slice(1).join(" ")}</b><small>${desc}</small></span><span class="st-art ${cls}">${imgs.map(u => `<img src="${u}" alt="" />`).join("")}</span>`;
    return key === "map" ? `<a class="st-card" href="${tab.getAttribute("href")}">${body}</a>` : `<button class="st-card" type="button" data-go="${key}">${body}</button>`;
  };
  const heroes = HEROES.slice().sort((a, b) => b.rarity - a.rarity || limitedRank(a) - limitedRank(b) || a.id - b.id);
  const page = document.createElement("div");
  page.innerHTML = `<div class="st-grid">${START_CARDS.map(card).join("")}</div>
    <div class="st-head"><div class="cx-sec">最新消息<small></small></div><a class="btn" href="${NEWS_URL}" target="_blank" rel="noopener noreferrer">到官網看全部</a></div>
    <div class="st-news"></div>
    <div class="st-head"><div class="cx-sec">角色一覽</div><button class="btn" type="button" data-go="heroes">查看全部</button></div>
    <div class="st-heroes">${heroes.map(h => `<div class="cx-card r${h.rarity}" data-hero="${h.id}">
      <div class="cx-img"><img class="pic" src="${heroPic(h.id)}" alt="${h.name}" loading="lazy" /><div class="cx-elems">${h.elems.map(elemImg).join("")}</div></div>
      <div class="cx-info"><div class="cx-name">${h.name}</div></div></div>`).join("")}</div>`;
  page.querySelectorAll("[data-go]").forEach(b => { b.onclick = () => document.querySelector(`.main-tab[data-section="${b.dataset.go}"]`).click(); });
  page.querySelectorAll("[data-hero]").forEach(c => { c.onclick = () => openHeroModal(HEROES.find(h => h.id === +c.dataset.hero)); });
  fillNews(page.querySelector(".st-news"), page.querySelector(".st-head small"));
  list.appendChild(page);
  document.getElementById("stats").textContent = "";
}

function renderHeroesPage(list) {
  const bar = document.createElement("div");
  bar.className = "cx-bar";
  bar.appendChild(cxRow("稀有度", [[0, "全部"], [5, "★★★★★"], [4, "★★★★"]], heroFilter.rarity, v => { heroFilter.rarity = +v; render(); }));
  bar.appendChild(cxRow("屬性", [[0, "全部"], ...[1, 6, 5, 7, 4, 2, 3, 8, 9].map(e => [e, elemImg(e) + ELEM_NAME[e]])], heroFilter.elem, v => { heroFilter.elem = +v; render(); }));
  bar.appendChild(cxRow("職業", [["", "全部"], ...PROFS.map(p => [p, p])], heroFilter.prof, v => { heroFilter.prof = v; render(); }));
  bar.appendChild(cxSearch(heroFilter.q, q => { heroFilter.q = q; drawGrid(); }));
  list.appendChild(bar);
  const count = document.createElement("div"); count.className = "cx-count"; list.appendChild(count);
  const grid = document.createElement("div"); grid.className = "cx-grid"; list.appendChild(grid);
  // 分組：限定 SSR → SSR → SR（每組從新的一行開始）
  const sorted = HEROES.slice().sort((a, b) => b.rarity - a.rarity || limitedRank(a) - limitedRank(b) || a.id - b.id);
  function drawGrid() {
    const shown = sorted.filter(h =>
      (!heroFilter.rarity || h.rarity === heroFilter.rarity) &&
      (!heroFilter.elem || h.elems.includes(heroFilter.elem)) &&
      (!heroFilter.prof || h.prof === heroFilter.prof) &&
      (!heroFilter.q || h.name.includes(heroFilter.q)));
    count.textContent = `共 ${HEROES.length} 名角色，顯示 ${shown.length} 名`;
    grid.innerHTML = "";
    let group = "";
    shown.forEach(h => {
      const g = (isLimited(h) ? "限定 " : "") + SOUL_RANK[h.rarity];
      if (g !== group) {
        group = g;
        const head = document.createElement("div");
        head.className = "cx-group";
        head.textContent = g;
        grid.appendChild(head);
      }
      const c = document.createElement("div");
      c.className = "cx-card r" + h.rarity;
      c.innerHTML = `
        <div class="cx-img"><img class="pic" src="assets/hero_card/${h.id}.webp" alt="${h.name}" loading="lazy" />
          <div class="cx-elems">${h.elems.map(elemImg).join("")}</div>${isLimited(h) ? '<span class="cx-lim">限定</span>' : ""}</div>
        <div class="cx-info"><div class="cx-name">${h.name}</div>
          <div class="cx-stars">${"★".repeat(h.rarity)}</div>
          <div class="cx-sub">${[h.prof, h.group].filter(Boolean).join("・")}</div></div>`;
      c.onclick = () => openHeroModal(h);
      grid.appendChild(c);
    });
  }
  drawGrid();
  document.getElementById("stats").textContent = "";
}

let heroSkillLv = 11;   // Lv100、臨階 XII、星賜全裝時的技能等級
let heroStatLv = 100;
function openHeroModal(h) {
  const modal = document.getElementById("kiboModal");
  const box = document.getElementById("kiboModalBox");
  box.classList.add("cx-modal");
  const img = h.full ? `assets/hero_full/${h.id}.webp` : `assets/hero_card/${h.id}.webp`;
  let tab = -1;   // -1＝角色數值，其餘為 h.skills 的索引
  const drawStats = () => {
    const byLv = HERO_STATS[h.id], st = byLv[heroStatLv];
    box.querySelector("#cxSkill").innerHTML = `
      <div class="cx-lv"><span>角色等級</span>${Object.keys(byLv).map(lv => `<button class="btn${+lv === heroStatLv ? " active" : ""}" data-herolv="${lv}">Lv${lv}</button>`).join("")}</div>
      <table class="cx-stat-tbl"><thead><tr><th>屬性</th><th class="n">等級基礎</th><th class="n">臨階 ${ROMAN[st.linjie]}＋星賜全裝</th><th class="n">合計</th></tr></thead>
        <tbody>${Object.entries(st.base).map(([k, v]) => `<tr><td>${k}</td><td class="n">${v}</td><td class="n">+${st.attrs[k] || 0}</td><td class="n">${v + (st.attrs[k] || 0)}</td></tr>`).join("")}</tbody></table>
      <div class="cx-stat-note">技能等級：${st.skills.map(([k, v]) => `${k} Lv${v}`).join("｜")}<br>不含裝備、靈子、奇波、定弦與好感加成</div>`;
    box.querySelectorAll("#cxSkill [data-herolv]").forEach(b => b.onclick = () => { heroStatLv = +b.dataset.herolv; drawStats(); });
  };
  const drawSkill = () => {
    box.querySelectorAll(".cx-sk-tab").forEach(b => b.classList.toggle("active", +b.dataset.tab === tab));
    if (tab < 0) { drawStats(); return; }
    const sk = h.skills[tab];
    const multi = sk.vals.length > 1;
    const lv = multi ? Math.min(heroSkillLv, sk.vals.length) : 1;
    const meta = [sk.cd ? `冷卻 ${sk.cd} 秒` : "", sk.sp ? `能量 ${sk.sp}` : ""].filter(Boolean).join("｜");
    box.querySelector("#cxSkill").innerHTML = `
      ${multi ? `<div class="cx-lv"><span>技能等級</span>${sk.vals.map((_, i) => `<button class="btn${i + 1 === lv ? " active" : ""}" data-lv="${i + 1}">Lv${i + 1}</button>`).join("")}</div>` : ""}
      <div class="cx-skill">
        <div class="cx-skill-head"><span class="cx-skill-type">${sk.type}</span><span class="cx-skill-name">${sk.name}</span><span class="cx-skill-meta">${meta}</span></div>
        <div class="cx-desc">${fillTpl(sk.tpl, sk.vals[lv - 1] || [])}</div>
        ${sk.flavor ? `<div class="cx-flavor">✦ ${sk.flavor}</div>` : ""}
      </div>`;
    box.querySelectorAll("#cxSkill [data-lv]").forEach(b => b.onclick = () => { heroSkillLv = +b.dataset.lv; drawSkill(); });
  };
  const grades = h.grades.map((g, i) => `<div class="cx-grade"><div class="no">${i + 1}</div><div><div class="t">${g.title}</div><div class="d">${g.text}</div></div></div>`).join("");
  box.innerHTML = `
      <button class="modal-close" id="cxClose">✕</button>
      <div class="cx-head">
        <div class="cx-head-img"><img src="${img}" alt="${h.name}" /></div>
        <div class="cx-head-main">
          <div class="cx-stars" style="font-size:16px;">${"★".repeat(h.rarity)}</div>
          <div class="cx-title">${h.name}</div>
          <div class="cx-tags">${h.elems.map(e => `<span class="cx-tag">${elemImg(e)}${ELEM_NAME[e]}屬性</span>`).join("")}${h.prof ? `<span class="cx-tag">${h.prof}</span>` : ""}</div>
          <div class="cx-facts">
            ${h.group ? `<div class="cx-fact"><div class="k">陣營</div><div class="v">${h.group}</div></div>` : ""}
            ${h.birthday ? `<div class="cx-fact"><div class="k">生日</div><div class="v">${h.birthday}</div></div>` : ""}
          </div>
          <div class="cx-sk-tabs"><button class="cx-sk-tab" data-tab="-1"><small>數值</small><b>角色數值</b></button>${h.skills.map((sk, i) => `<button class="cx-sk-tab" data-tab="${i}"><small>${sk.type}</small><b>${sk.name}</b></button>`).join("")}</div>
          <div id="cxSkill"></div>
        </div>
      </div>
      ${h.intro ? `<div class="cx-sec">角色介紹</div><div class="cx-intro">${h.intro.replace(/\\n/g, "<br>")}</div>` : ""}
      ${grades ? `<div class="cx-sec">定弦</div>${grades}` : ""}`;
  box.querySelectorAll(".cx-sk-tab").forEach(b => b.onclick = () => { tab = +b.dataset.tab; drawSkill(); });
  box.querySelector("#cxClose").onclick = closeCxModal;
  drawSkill();
  modal.classList.remove("hidden");
  box.scrollTop = 0;
}

function renderSoulsPage(list) {
  const bar = document.createElement("div");
  bar.className = "cx-bar";
  bar.appendChild(cxRow("稀有度", [[0, "全部"], [5, "SSR"], [4, "SR"], [3, "R"]], soulFilter.rarity, v => { soulFilter.rarity = +v; render(); }));
  bar.appendChild(cxRow("職業", [["", "全部"], ...PROFS.map(p => [p, p]), ["-", "不限職業"]], soulFilter.prof, v => { soulFilter.prof = v; render(); }));
  bar.appendChild(cxSearch(soulFilter.q, q => { soulFilter.q = q; drawGrid(); }));
  list.appendChild(bar);
  const count = document.createElement("div"); count.className = "cx-count"; list.appendChild(count);
  const grid = document.createElement("div"); grid.className = "cx-grid"; list.appendChild(grid);
  // 分組：限定 SSR → SSR → 限定 SR → SR → R（每組從新的一行開始）
  const sorted = SOULS.slice().sort((a, b) => b.rarity - a.rarity || b.limited.length - a.limited.length || b.id - a.id);
  function drawGrid() {
    const shown = sorted.filter(s =>
      (!soulFilter.rarity || s.rarity === soulFilter.rarity) &&
      (!soulFilter.prof || (soulFilter.prof === "-" ? !s.prof : s.prof === soulFilter.prof)) &&
      (!soulFilter.q || s.name.includes(soulFilter.q)));
    count.textContent = `共 ${SOULS.length} 張靈子，顯示 ${shown.length} 張`;
    grid.innerHTML = "";
    let group = "";
    shown.forEach(s => {
      const g = (s.limited.length ? "限定 " : "") + SOUL_RANK[s.rarity];
      if (g !== group) {
        group = g;
        const h = document.createElement("div");
        h.className = "cx-group";
        h.textContent = g;
        grid.appendChild(h);
      }
      const c = document.createElement("div");
      c.className = "cx-card r" + s.rarity;
      c.innerHTML = `
        <div class="cx-img"><img class="pic" src="assets/soul_card/${s.id}.webp" alt="${s.name}" loading="lazy" />
          <span class="cx-rar r${s.rarity}">${SOUL_RANK[s.rarity]}</span>${s.limited.length ? '<span class="cx-lim">限定</span>' : ""}</div>
        <div class="cx-info"><div class="cx-name">${s.name}</div>
          <div class="cx-sub">${[s.prof || "不限職業", s.face].filter(Boolean).join("・")}</div></div>`;
      c.onclick = () => openSoulModal(s);
      grid.appendChild(c);
    });
  }
  drawGrid();
  document.getElementById("stats").textContent = "";
}

let soulStar = 1;
// 數值：比例屬性存的是萬分比的百倍（750 → 7.5%）
const soulVal = (a, v) => a.ratio ? (v / 100).toFixed(1).replace(/\\.0$/, "") + "%" : v;
let soulLv = 100;
function openSoulModal(s) {
  const modal = document.getElementById("kiboModal");
  const box = document.getElementById("kiboModalBox");
  box.classList.add("cx-modal");
  const maxLv = s.stats.length;
  const draw = () => {
    const stars = s.skill.vals.map((_, i) => `<button class="btn${soulStar === i + 1 ? " active" : ""}" data-star="${i + 1}">${i + 1} 星</button>`).join("");
    box.innerHTML = `
      <button class="modal-close" id="cxClose">✕</button>
      <div class="cx-head">
        <div class="cx-head-img" style="background:none;border:none;"><img src="assets/soul/${s.id}.webp" alt="${s.name}" /></div>
        <div class="cx-head-main">
          <span class="cx-rar r${s.rarity}" style="position:static;font-size:13px;">${SOUL_RANK[s.rarity]}</span>
          <div class="cx-title">${s.name}</div>
          <div class="cx-facts">
            <div class="cx-fact"><div class="k">職業限定</div><div class="v">${s.prof || "不限職業"}</div></div>
            ${s.face ? `<div class="cx-fact"><div class="k">卡面角色</div><div class="v">${s.face}</div></div>` : ""}
            ${s.way ? `<div class="cx-fact"><div class="k">取得方式</div><div class="v">${s.way}</div></div>` : ""}
          </div>
          <div class="cx-lv cx-soul-lv"><span>等級</span><input type="range" min="1" max="${maxLv}" id="cxSoulLv" /><b id="cxSoulLvVal"></b></div>
          <div class="cx-lv">${[1, ...s.caps].map(v => `<button class="btn" data-soullv="${v}">Lv${v}</button>`).join("")}</div>
          <table class="cx-stat-tbl"><thead><tr><th>屬性</th><th class="n" id="cxSoulLvHead"></th></tr></thead><tbody id="cxSoulStats"></tbody></table>
        </div>
      </div>
      <div class="cx-sec">靈子效果${s.skill.name ? `：${s.skill.name}` : ""}</div>
      <div class="cx-star-btns">${stars}</div>
      <div class="cx-skill"><div class="cx-desc">${fillTpl(s.skill.tpl, s.skill.vals[soulStar - 1] || [])}</div></div>
      ${s.story ? `<div class="cx-flavor" style="white-space:pre-line;">${s.story}</div>` : ""}`;
    box.querySelectorAll("[data-star]").forEach(b => { b.onclick = () => { soulStar = +b.dataset.star; const y = box.scrollTop; draw(); box.scrollTop = y; }; });
    box.querySelector("#cxClose").onclick = closeCxModal;
    // 等級：拉桿或突破等級按鈕切換，只更新屬性表
    const range = box.querySelector("#cxSoulLv");
    const drawStats = () => {
      const lv = Math.min(soulLv, maxLv);
      range.value = lv;
      box.querySelector("#cxSoulLvVal").textContent = `Lv ${lv}`;
      box.querySelector("#cxSoulLvHead").textContent = `Lv ${lv}`;
      box.querySelector("#cxSoulStats").innerHTML = s.attrs.map((a, i) => `<tr><td>${a.name}</td><td class="n">${soulVal(a, s.stats[lv - 1][i])}</td></tr>`).join("");
      box.querySelectorAll("[data-soullv]").forEach(b => b.classList.toggle("active", +b.dataset.soullv === lv));
    };
    range.oninput = () => { soulLv = +range.value; drawStats(); };
    box.querySelectorAll("[data-soullv]").forEach(b => { b.onclick = () => { soulLv = +b.dataset.soullv; drawStats(); }; });
    drawStats();
  };
  draw();
  modal.classList.remove("hidden");
  box.scrollTop = 0;
}

// ===== 角色養成工具試算（資料來自遊戲設定表：data/planner.json） =====
const ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];
const GOLD = "c2";                 // 尤尼
const PL_THUMB = 22;               // 滑桿把手寬度，和 .pl-slide 的樣式一致
const STAMINA_PER_DAY = 240;       // 每 6 分鐘回 1 點
const ELEM_PARTICLES = ["c702", "c701", "c704", "c705", "c706", "c703", "c700", "c707", "c708"];
const plan = { hero: 104001, from: 1, to: 8, lv0: 1, lv1: 90, star: 60, boss: false };
const plFmt = n => Math.ceil(n).toLocaleString();
const plImg = k => `<img src="assets/mat/${k}.webp" alt="${PLANNER.mats[k].n}" title="${PLANNER.mats[k].n}" loading="lazy" />`;
// 首領星賜＝四種稀有度共用一個首領；週本素材＝每個週本固定一種
const PL_WEEK_MAT = PLANNER.week.map(w => Object.keys(w.tiers[0].d).find(k => k !== GOLD && !(k in PLANNER.crystal)));

function plGifts() {
  const n = {};
  PLANNER.heroes[plan.hero].g.slice(plan.from - 1, plan.to).flat().forEach(k => { n[k] = (n[k] || 0) + 1; });
  return n;
}

function plCalc() {
  const need = {}, got = {}, runs = new Map(), locked = [];
  const add = (o, k, n) => { o[k] = (o[k] || 0) + n; };
  // 已解鎖的階級裡，value 最高的那一階（同值取較高階）
  const best = (stage, value) => stage.tiers.filter(t => t.u <= plan.star && value(t.d) > 0)
    .reduce((b, t) => !b || value(t.d) >= value(b.d) ? t : b, null);
  const farm = (stage, tier, n, kind) => {
    const id = stage.n + tier.t, r = runs.get(id) || { stage, tier, kind, n: 0 };
    r.n += n; runs.set(id, r);
    Object.entries(tier.d).forEach(([k, v]) => add(got, k, v * n));
  };

  PLANNER.heroes[plan.hero].c.slice(plan.from - 1, plan.to - 1).forEach(c => Object.entries(c).forEach(([k, n]) => add(need, k, n)));
  const exp = PLANNER.exp.slice(plan.lv0 - 1, plan.lv1 - 1).reduce((a, v) => a + v, 0);
  add(need, GOLD, Math.floor(exp * PLANNER.expGold));

  const gifts = plGifts();
  if (plan.boss) PLANNER.boss.forEach(b => {
    const keys = Object.keys(gifts).filter(k => b.tiers.some(t => t.d[k])).sort((x, y) => PLANNER.mats[y].r - PLANNER.mats[x].r);
    keys.forEach(k => {   // 先刷稀有的，順便掉的低階星賜會抵掉後面的需求
      const rest = gifts[k] - (got[k] || 0), tier = best(b, d => d[k] || 0);
      if (rest > 0 && tier) farm(b, tier, Math.ceil(rest / tier.d[k]), "首領挑戰");
    });
  });
  Object.entries(gifts).forEach(([k, n]) => {
    const craft = Math.max(0, n - (got[k] || 0));
    Object.entries(PLANNER.gifts[k]).forEach(([m, c]) => add(need, m, c * craft));
  });

  PLANNER.week.forEach((w, i) => {
    const k = PL_WEEK_MAT[i], rest = need[k];
    if (!rest) return;
    const tier = best(w, d => d[k] || 0);
    if (tier) farm(w, tier, Math.ceil(rest / tier.d[k]), "往厄殘影"); else locked.push(PLANNER.mats[k].n);
  });

  const expOf = d => Object.entries(PLANNER.crystal).reduce((a, [k, v]) => a + (d[k] || 0) * v, 0);
  const sideExp = expOf(got), sideGold = got[GOLD] || 0, expRest = exp - sideExp;
  if (expRest > 0) { const t = best(PLANNER.crys, expOf); farm(PLANNER.crys, t, Math.ceil(expRest / expOf(t.d)), "基礎材料"); }
  const goldRest = need[GOLD] - sideGold;
  if (goldRest > 0) { const t = best(PLANNER.gold, d => d[GOLD]); farm(PLANNER.gold, t, Math.ceil(goldRest / t.d[GOLD]), "基礎材料"); }

  const list = [...runs.values()];
  return { need, gifts, sideExp, sideGold, locked, runs: list,
    stamina: list.reduce((a, r) => a + r.n * r.stage.sta, 0),
    weekRuns: list.filter(r => r.kind === "往厄殘影").reduce((a, r) => a + r.n, 0) };
}

const plMat = (k, n) => `<div class="pl-mat">${plImg(k)}<span><strong>${PLANNER.mats[k].n}</strong><b>×${plFmt(n)}</b></span></div>`;

function renderPlanResult(head, out) {
  const c = plCalc();
  const warn = [], req = PLANNER.lvreq[plan.to - 1], cap = PLANNER.starCap.find(([, lv]) => plan.lv1 <= lv);
  if (plan.lv1 < req) warn.push(`臨階 ${ROMAN[plan.to]} 需要角色 Lv${req}，目標等級不夠。`);
  if (cap[0] > plan.star) warn.push(`角色要升到 Lv${plan.lv1}，星識等級需要 ${cap[0]}。`);
  if (c.locked.length) warn.push(`${c.locked.join("、")}：星識等級 ${PLANNER.week[0].tiers[0].u} 才能刷，沒有算進體力。`);
  const giftKeys = Object.keys(c.gifts).sort((a, b) => PLANNER.mats[b].r - PLANNER.mats[a].r || a.localeCompare(b));
  const weekKeys = PL_WEEK_MAT.filter(k => PLANNER.heroes[plan.hero].c.some(cost => cost[k]));
  head.innerHTML = `
    <div class="pl-warn">${warn.join("<br>")}</div>
    <div class="pl-sum">${[["總體力", plFmt(c.stamina)], ["自然恢復約", plFmt(c.stamina / STAMINA_PER_DAY) + " 天"], ["往厄殘影", c.weekRuns + " 場"], ["尤尼總共要", plFmt(c.need[GOLD])]]
      .map(([t, v]) => `<div class="pl-tile"><small>${t}</small><b>${v}</b></div>`).join("")}</div>`;
  out.innerHTML = `
    <div class="pl-cols">
      <div><h3 class="cx-sec">體力花在哪裡</h3><p class="pl-note">${c.sideGold || c.sideExp
        ? `已扣掉往厄殘影${plan.boss ? "、首領挑戰" : ""}順便掉的 ${plFmt(c.sideGold)} 尤尼、${plFmt(c.sideExp)} 經驗。` : "依星識等級選已解鎖、單場掉最多的那一階。"}</p>
        <div class="pl-runs">${c.runs.slice().sort((a, b) => b.n * b.stage.sta - a.n * a.stage.sta).map(r => {
      const sta = r.n * r.stage.sta;
      return `<div class="pl-run"><div class="pl-run-top"><b>${r.stage.n} ${ROMAN[r.tier.t]}</b><small>${r.kind}・${r.n} 場 × ${r.stage.sta} 體力</small><em>${plFmt(sta)}</em></div>
        <div class="pl-bar"><i style="width:${sta / c.stamina * 100}%"></i></div>
        <div class="pl-drops">每場${Object.entries(r.tier.d).map(([k, v]) => `<span>${plImg(k)}×${v.toLocaleString()}</span>`).join("")}</div></div>`;
    }).join("") || `<p class="pl-note">不用刷體力。</p>`}</div></div>
      <div><h3 class="cx-sec">總共需要</h3>
        <p class="pl-note">目前臨階的星賜當作還沒裝。升級每 1 點經驗花 ${PLANNER.expGold} 尤尼，已經算進去。元素微粒日常委託不會掉，不算進體力。</p>
        <div class="pl-mats">${[GOLD, ...weekKeys, ...ELEM_PARTICLES].filter(k => c.need[k]).map(k => plMat(k, c.need[k])).join("")}</div></div>
    </div>
    <h3 class="cx-sec">要裝的星賜（臨階 ${ROMAN[plan.from]}${plan.from === plan.to ? "" : " ～ " + ROMAN[plan.to]}，共 ${(plan.to - plan.from + 1) * 5} 個）</h3>
    <div class="pl-mats">${giftKeys.map(k => plMat(k, c.gifts[k])).join("")}</div>`;
}

function renderPlannerPage(list) {
  const h = HEROES.find(x => x.id === plan.hero);
  // 限定排最前（新的在前），其餘照編號
  const slider = (name, keys, max) => `<div class="pl-row"><span>${name}</span><div class="pl-slide">${keys.map(k =>
    `<input type="range" min="1" max="${max}" value="${plan[k]}" data-set="${k}" aria-label="${(keys.length === 1 ? "" : k === keys[0] ? "目前" : "目標") + name}" />`).join("")}</div><b></b></div>`;
  list.innerHTML = `
    <div class="cx-bar">${[5, 4].map(rarity => `<div class="pl-group r${rarity}"><b>${SOUL_RANK[rarity]}</b><div class="pl-heroes">${HEROES.filter(x => x.rarity === rarity).sort((a, b) => limitedRank(a) - limitedRank(b) || a.id - b.id).map(x =>
      `<button class="pl-hero${x.id === plan.hero ? " active" : ""}" data-hero="${x.id}"><img src="assets/hero_card/${x.id}.webp" alt="" />${isLimited(x) ? "<i>限定</i>" : ""}${x.name}</button>`).join("")}</div></div>`).join("")}</div>
    <div class="pl-top"><div class="pl-pic"><img src="assets/hero_card/${h.id}.webp" alt="" /><b>${h.name}</b></div><div>
    <div class="pl-set">
      ${slider("臨階", ["from", "to"], 12)}${slider("星識等級", ["star"], 100)}
      ${slider("等級", ["lv0", "lv1"], 100)}<div class="pl-row"><span>星賜</span><div class="pl-seg">
        <button class="btn" data-boss="0">全部合成</button><button class="btn" data-boss="1">首領會掉的用刷的</button></div></div>
    </div>
    <div class="pl-head"></div></div></div>
    <div class="pl-out"></div>`;
  list.querySelectorAll("[data-hero]").forEach(b => { b.onclick = () => {
    const pos = [...list.querySelectorAll(".pl-heroes")].map(x => x.scrollLeft);   // 手機角色列可左右滑，重畫後停在原位
    plan.hero = +b.dataset.hero;
    render();
    list.querySelectorAll(".pl-heroes").forEach((x, i) => { x.scrollLeft = pos[i]; });
  }; });
  const showPlan = () => {
    list.querySelectorAll(".pl-slide").forEach(box => {
      const ends = [...box.children], pct = x => (x.value - 1) / (x.max - 1) * 100;
      ends.forEach(x => { x.value = plan[x.dataset.set]; });
      box.style.setProperty("--a", (ends.length > 1 ? pct(ends[0]) : 0) + "%");
      box.style.setProperty("--b", pct(ends[ends.length - 1]) + "%");
      const text = x => x.max === "12" ? ROMAN[x.value] : ends.length > 1 ? "Lv" + x.value : x.value;
      box.nextElementSibling.textContent = ends.map(text).join(" → ");
    });
    list.querySelectorAll("[data-boss]").forEach(b => b.classList.toggle("active", (b.dataset.boss === "1") === plan.boss));
    renderPlanResult(list.querySelector(".pl-head"), list.querySelector(".pl-out"));
  };
  const setPlan = (key, n) => {
    plan[key] = n;
    // 目前不能高於目標：另一頭被推著走
    if (plan.from > plan.to) plan[key === "from" ? "to" : "from"] = n;
    if (plan.lv0 > plan.lv1) plan[key === "lv0" ? "lv1" : "lv0"] = n;
    showPlan();
  };
  list.querySelectorAll("[data-set]").forEach(x => { x.oninput = () => setPlan(x.dataset.set, +x.value); });
  // 整條軌道都能按：抓最近的一頭，按住就跟著走（原生把手太小，按偏就拖不動）
  list.querySelectorAll(".pl-slide").forEach(box => {
    const ends = [...box.children], max = +ends[0].max;
    let held;
    const valueAt = e => {
      const r = box.getBoundingClientRect(), pos = (e.clientX - r.left - PL_THUMB / 2) / (r.width - PL_THUMB);
      return Math.round(Math.min(1, Math.max(0, pos)) * (max - 1)) + 1;
    };
    box.onpointerdown = e => {
      const n = valueAt(e), low = ends[0], high = ends[ends.length - 1];
      const toLow = Math.abs(low.value - n), toHigh = Math.abs(high.value - n);
      // 兩頭疊在一起時：往左按或已經在最右端就抓左頭，否則抓右頭
      held = toLow < toHigh || (toLow === toHigh && (n < +low.value || +low.value === max)) ? low : high;
      box.setPointerCapture(e.pointerId);
      setPlan(held.dataset.set, n);
    };
    box.onpointermove = e => { if (box.hasPointerCapture(e.pointerId)) setPlan(held.dataset.set, valueAt(e)); };
  });
  list.querySelectorAll("[data-boss]").forEach(b => { b.onclick = () => { plan.boss = b.dataset.boss === "1"; showPlan(); }; });
  showPlan();
  document.getElementById("stats").textContent = "";
}

function closeCxModal() {
  document.getElementById("kiboModal").classList.add("hidden");
  document.getElementById("kiboModalBox").classList.remove("cx-modal");
}

document.getElementById("themeToggle").onclick = () => {
  const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  document.documentElement.dataset.theme = next;
  localStorage.setItem("theme", next);
};

document.querySelectorAll(".main-tab").forEach(t => {
  t.onclick = () => {
    document.querySelectorAll(".main-tab").forEach(x => x.classList.remove("active"));
    t.classList.add("active");
    section = t.dataset.section;
    const isPokedex = section === "pokedex";
    document.getElementById("pokedexFilters").classList.toggle("hidden", !isPokedex);
    document.getElementById("controlsBar").classList.toggle("hidden", !isPokedex);
    document.getElementById("search").value = "";
    render();
    window.scrollTo(0, 0);   // 分頁列固定在頂端、捲到哪都能點，換分頁後從新分頁的開頭看起
  };
});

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
const urlTab = new URLSearchParams(location.search).get("tab") || "start";
document.querySelector(`.main-tab[data-section="${urlTab}"]`)?.click();
(() => {
  const b = document.getElementById("toTop");
  // 只在「奇波圖鑑」「角色圖鑑」「靈子圖鑑」「裝備圖鑑」「角色配隊」顯示
  const TOP_TABS = ["pokedex", "heroes", "souls", "equip", "teams"];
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

with open(os.path.join(out_dir, "data", "heroes.json"), "r", encoding="utf-8") as f:
    heroes_data = json.load(f)

# 角色數值：各等級的基礎屬性、臨階＋星賜加成與技能等級
with open(os.path.join(out_dir, "data", "level_gates.json"), "r", encoding="utf-8") as f:
    hero_stats = {
        hid: {lv: {"linjie": v["linjie"], "base": v["base"], "attrs": v["attrs"],
                   "skills": [[s["slot"], s["level"]] for s in v["skills"]]}
              for lv, v in h["byLevel"].items()}
        for hid, h in json.load(f)["heroes"].items()}

with open(os.path.join(out_dir, "data", "souls.json"), "r", encoding="utf-8") as f:
    souls_data = json.load(f)

with open(os.path.join(out_dir, "data", "planner.json"), "r", encoding="utf-8") as f:
    planner_data = json.load(f)

# ---- 明亮／黑夜模式 ----
# 版面上寫死的顏色（約 430 處，含 JS 組出來的 inline style）在產生時換成 CSS 變數：
# 深色＝原本的顏色（畫面不變），亮色＝light_rgb() 換算的米白系配色。只處理版面範本，不碰插入的遊戲資料。
import colorsys

WARM_HUE = 38 / 360   # 亮色中性色的色相（參考米白 #f1eadc、深棕 #3b2e22）
LIGHT_FIX = {   # 強調色：深色版天藍 → 明亮版金棕（比參考站 #93651a 略深，米白底上對比 ≥ 4.5）
    '--c-38bdf8': '#865a17', '--c-0ea5e9': '#865a17', '--c-0284c7': '#8f6420', '--c-2563eb': '#7a5214',
    '--c-7dd3fc': '#7a5418', '--c-f59e0b': '#865a17', '--r-56-189-248': '134,90,23', '--r-2-132-199': '134,90,23',
}
MASK_RGB = (2, 6, 23)            # 彈窗遮罩：明亮版改半透明深棕，不要洗白整頁
MASK_LIGHT = (59, 46, 34)


def light_rgb(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    chroma = (max(r, g, b) - min(r, g, b)) / 255   # 色彩濃度；深藍灰的 HLS 飽和度會偏高，不能拿來判斷
    if l < 0.03:                        # 純黑（陰影）→ 深棕，陰影仍看得到
        return (90, 70, 50)
    if chroma < 0.22:                   # 中性色（藍灰底、灰字）→ 米白／深棕
        if l <= 0.22:                   # 底色、卡片：越深的換成越淺的米白
            nl, ns = min(0.975, 0.905 + (l - 0.06) / 0.16 * 0.06), 0.42
        elif l <= 0.42:                 # 框線、hover 底
            nl, ns = 0.86 - (l - 0.22) / 0.2 * 0.09, 0.3
        else:                           # 文字：淺字換深字（主文字最深、灰色次要字稍淺，但都要看得清楚）
            nl, ns = 0.62 - (l - 0.42) / 0.58 * 0.43, 0.25
            while _contrast(_hls(WARM_HUE, nl, ns), LIGHT_PAPER) < MUTED_CONTRAST and nl > 0.12:
                nl -= 0.02
        h = WARM_HUE
    else:                               # 彩色：保留色相，調到米白底上看得清楚的深淺
        ns, nl = s * 0.85, light_rgb_l(l)   # 淺色（淡粉、淡藍）→ 同色系深色；其餘調到中等深淺
    rr, gg, bb = colorsys.hls_to_rgb(h, nl, ns)
    return tuple(round(x * 255) for x in (rr, gg, bb))


HEX_RE = re.compile(r'(?<=[\s:,("\'])#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b')
RGB_RE = re.compile(r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(,\s*[\d.]+\s*)?\)')
PROP_RE = re.compile(r'\s*([a-zA-Z-]+)\s*:')
LIGHT_PAPER = (246, 240, 232)   # 明亮模式卡片底（米白），字色對它算對比
TEXT_CONTRAST = 6.0             # 彩色字對米白的對比；留餘裕，放在較深的淡色底（如金色標籤）上也看得清楚
MUTED_CONTRAST = 5.0            # 灰色次要字對米白的最低對比


def _lum(rgb):
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (f(x / 255) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _hls(h, l, s):
    return tuple(round(x * 255) for x in colorsys.hls_to_rgb(h, l, s))


def light_fg(r, g, b):
    """字色：一律換成在米白底上看得清楚的深色（同色系）。"""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if (max(r, g, b) - min(r, g, b)) / 255 < 0.22:      # 中性色
        if l <= 0.42: return _hls(WARM_HUE, 0.19, 0.25)  # 原本是亮色底上的深字 → 深棕
        return light_rgb(r, g, b)
    nl, ns = min(0.45, light_rgb_l(l)), s * 0.85
    while _contrast(_hls(h, nl, ns), LIGHT_PAPER) < TEXT_CONTRAST and nl > 0.12:   # 黃、綠等亮色要壓得更深
        nl -= 0.02
    return _hls(h, nl, ns)


def light_bg(r, g, b):
    """實心底色：彩色換成同色系的淺底（配深色字），中性色照一般換法。"""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if (max(r, g, b) - min(r, g, b)) / 255 < 0.22:
        if l > 0.42: return _hls(WARM_HUE, 0.86, 0.3)    # 原本的淺灰底 → 淺米色底
        return light_rgb(r, g, b)
    return _hls(h, 0.87, min(0.75, s * 0.8))


def light_rgb_l(l):
    return 0.32 if l > 0.75 else max(0.3, min(0.55, 1.02 - l))


def color_role(text, pos, alpha=1.0):
    """這個顏色用在哪：'f' 字色、'b' 實心底色、'' 其他（框線、陰影、半透明淡底、JS 常數）。"""
    j = max(text.rfind(c, 0, pos) for c in ';{"\'`\n')
    m = PROP_RE.match(text, j + 1)
    prop = m.group(1).lower() if m and m.end() <= pos else ''
    if prop in ('color', '-webkit-text-fill-color'): return 'f'
    if prop in ('background', 'background-color', 'background-image'):
        end = min(x for x in (text.find('}', pos), text.find('"', pos), len(text)) if x >= 0)
        if 'background-clip: text' in text[pos:end]: return 'f'   # 漸層文字：背景其實是字色
        if alpha >= 0.6: return 'b'
    return ''


def apply_theme(tpl):
    dark, light = {}, {}
    convert = {'f': light_fg, 'b': light_bg, '': light_rgb}

    def light_of(role, rgb, hexkey):
        if rgb == MASK_RGB: return MASK_LIGHT
        fix = LIGHT_FIX.get(hexkey)
        if fix:   # 強調色：字、框線用金棕；實心底用淺金
            frgb = tuple(int(fix.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)) if fix.startswith('#') else tuple(map(int, fix.split(',')))
            return light_bg(*frgb) if role == 'b' else frgb
        return convert[role](*rgb)

    def hex_sub(m):
        hx = m.group(1).lower()
        if len(hx) == 3: hx = ''.join(c * 2 for c in hx)
        role = color_role(m.string, m.start())
        key = f'--c{role}-{hx}'
        rgb = tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))
        dark[key] = '#' + hx
        light[key] = '#%02x%02x%02x' % light_of(role, rgb, '--c-' + hx)
        return f'var({key})'

    def rgb_sub(m):
        rgb = tuple(int(m.group(i)) for i in (1, 2, 3))
        alpha = float(m.group(4).strip(' ,')) if m.group(4) else 1.0
        role = color_role(m.string, m.start(), alpha)
        key = '--r%s-%d-%d-%d' % ((role,) + rgb)
        dark[key] = '%d,%d,%d' % rgb
        light[key] = '%d,%d,%d' % light_of(role, rgb, '--r-%d-%d-%d' % rgb)
        return f'rgba(var({key}){m.group(4) or ",1"})'

    out = RGB_RE.sub(rgb_sub, HEX_RE.sub(hex_sub, tpl))
    css = ('  :root { ' + ' '.join(f'{k}: {v};' for k, v in sorted(dark.items())) + ' }\n'
           '  html[data-theme="light"] { ' + ' '.join(f'{k}: {v};' for k, v in sorted(light.items())) + ' }\n')
    i = out.index('<style>') + len('<style>\n')
    return out[:i] + css + out[i:], len(dark)


html_template, theme_color_count = apply_theme(html_template)
print("明亮／黑夜模式：轉換顏色", theme_color_count, "種")

html_final = (
    html_template
    .replace("__DATA__", json.dumps(chains, ensure_ascii=False))
    .replace("__EXTRA__", json.dumps(extra_data, ensure_ascii=False))
    .replace("__ELEM_ICONS__", json.dumps(elem_icons, ensure_ascii=False))
    .replace("__HOME_GUIDE__", json.dumps(home_guide, ensure_ascii=False))
    .replace("__KIBO_SKILLS__", json.dumps(kibo_skills, ensure_ascii=False))
    .replace("__EQUIPMENT__", json.dumps(equipment_data, ensure_ascii=False))
    .replace("__HEROES__", json.dumps(heroes_data, ensure_ascii=False))
    .replace("__HERO_STATS__", json.dumps(hero_stats, ensure_ascii=False))
    .replace("__SOULS__", json.dumps(souls_data, ensure_ascii=False))
    .replace("__PLANNER__", json.dumps(planner_data, ensure_ascii=False))
    .replace("__TEAM_GUIDES__", json.dumps(team_guides_data, ensure_ascii=False))
)
with open(out_html, "w", encoding="utf-8") as f:
    f.write(html_final)
print("Generated HTML:", out_html, "Chains:", len(chains))
