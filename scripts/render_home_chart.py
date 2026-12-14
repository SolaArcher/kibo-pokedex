import json, pathlib, re, base64, io, urllib.request
from PIL import Image, ImageDraw, ImageFont

root = pathlib.Path(__file__).resolve().parent.parent  # 網站資料夾 = 這支腳本的上一層
home_data = json.load((root / 'data' / 'home_guide.json').open(encoding='utf-8'))

# 額外載入牧場 4 隻賺錢主力頭像 (從 index.html CHAINS 取得)
html = (root / 'index.html').read_text('utf-8')
m = re.search(r'const CHAINS = (\[.*?\]);', html, re.S)
chains = json.loads(m.group(1))
chain_imgs = {}
def walk(x):
    if isinstance(x, dict):
        if 'name' in x and 'img' in x:
            chain_imgs[x['name']] = x['img']
        for v in x.values(): walk(v)
    elif isinstance(x, list):
        for v in x: walk(v)
walk(chains)

def load_img(src):
    if not src:
        return None
    if isinstance(src, pathlib.Path):
        return Image.open(src).convert('RGBA') if src.exists() else None
    if src.startswith('data:image'):
        raw = base64.b64decode(src.split(',', 1)[1])
        return Image.open(io.BytesIO(raw)).convert('RGBA')
    if src.startswith('http'):
        req = urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=12) as r:
            return Image.open(io.BytesIO(r.read())).convert('RGBA')
    p = root / src
    if p.exists():
        return Image.open(p).convert('RGBA')
    return None

def paste_icon(canvas, im, x, y, size):
    if im is None:
        return
    im = im.copy()
    im.thumbnail((size, size), Image.Resampling.LANCZOS)
    ox = x + (size - im.width) // 2
    oy = y + (size - im.height) // 2
    canvas.alpha_composite(im, (ox, oy))

W, H = 2400, 2120
canvas = Image.new('RGBA', (W, H), '#0b1120')
draw = ImageDraw.Draw(canvas)

font_bold = r'C:\Windows\Fonts\msjhbd.ttc'
f_title = ImageFont.truetype(font_bold, 50)
f_sub = ImageFont.truetype(font_bold, 25)
f_h2 = ImageFont.truetype(font_bold, 32)
f_h3 = ImageFont.truetype(font_bold, 25)
f_num = ImageFont.truetype(font_bold, 28)
f_body = ImageFont.truetype(font_bold, 21)
f_small = ImageFont.truetype(font_bold, 19)
f_tag = ImageFont.truetype(font_bold, 19)

def rrect(xy, r, fill, outline=None, width=2):
    draw.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=width)

# === HEADER ===
rrect((36, 24, W-36, 140), 20, '#162032', '#38bdf8', 3)
draw.text((70, 38), '《藍色星原：旅謠》50等家園畢業視覺化配置圖（高清無損版）', fill='#ffffff', font=f_title)
draw.text((70, 98), '總計 20 隻打工奇波配置（優先推金技能 Lv3 / 紫技能 Lv2 備選）＋ 牧場防雷鐵則 ＋ 週入 1,000 萬生產線', fill='#e0f2fe', font=f_sub)

# === SECTION 1: 打工奇波工位配置（全寬 3×3 視覺卡片） ===
rrect((36, 160, W-36, 1170), 18, '#131c2e', '#38bdf8', 2)
draw.text((64, 178), '一、打工奇波工位配置（總計 20 隻｜全部設定「精確派駐」）', fill='#38bdf8', font=f_h2)
draw.text((64, 222), '• 工種評分 >= 50 即可上場、越高越好 ｜ 工作評分不受等級與進化影響 ｜ 優先選金技能（Lv3 金／Lv2 紫／Lv1 藍）', fill='#fef08a', font=f_body)

# 排序：先常駐主力，最後排平時不上場
order_cats = ['採礦', '照料', '耕種', '元素', '澆水', '伐木', '手工', '燃火', '鍛造']
by_cat = {h['cat']: h for h in home_data}
cat_colors = {
    '採礦': '#fbbf24', '照料': '#f472b6', '耕種': '#34d399',
    '元素': '#c084fc', '澆水': '#22d3ee', '伐木': '#4ade80',
    '手工': '#a78bfa', '燃火': '#fb923c', '鍛造': '#60a5fa',
}
cat_counts = {
    '採礦': '×5', '照料': '×5', '耕種': '×2',
    '元素': '×2', '澆水': '×1', '伐木': '×1',
    '手工': '×2', '燃火': '×1', '鍛造': '×1',
}

for idx, cat in enumerate(order_cats):
    h = by_cat[cat]
    col_i = idx % 3
    row_i = idx // 3
    cx = 64 + col_i * 764
    cy = 264 + row_i * 296
    col = cat_colors[cat]
    rrect((cx, cy, cx+742, cy+278), 16, '#1e293b', col, 2)

    # Top bar: 官方工種圖示 + 名稱 + 數量徽章 + 平時不上場標籤
    paste_icon(canvas, load_img(h['icon']), cx+16, cy+14, 44)
    draw.text((cx+70, cy+18), cat, fill='#ffffff', font=f_h2)
    cnt_txt = cat_counts[cat]
    rrect((cx+152, cy+16, cx+222, cy+54), 10, col)
    draw.text((cx+166, cy+18), cnt_txt, fill='#0b1120', font=f_num)
    if h.get('offDuty'):
        rrect((cx+234, cy+18, cx+380, cy+52), 8, '#4c1d95', '#c084fc', 2)
        draw.text((cx+248, cy+23), '平時不上場', fill='#ffffff', font=f_tag)

    # Left: 推薦奇波頭像區 (或照料/元素原本提示)
    klist = h.get('kiboInfo', [])
    if klist:
        rrect((cx+16, cy+68, cx+268, cy+262), 12, '#0f172a', '#475569', 1)
        if len(klist) == 1:
            ki = klist[0]
            paste_icon(canvas, load_img(f"assets/home/kibo/tex_icon_pet_{ki['id']}.png"), cx+68, cy+78, 140)
            bbox = draw.textbbox((0, 0), ki['name'], font=f_h3)
            tw = bbox[2] - bbox[0]
            draw.text((cx + 142 - tw // 2, cy+224), ki['name'], fill='#ffffff', font=f_h3)
        elif len(klist) == 2:
            for j, ki in enumerate(klist):
                kx = cx + 26 + j * 118
                paste_icon(canvas, load_img(f"assets/home/kibo/tex_icon_pet_{ki['id']}.png"), kx+4, cy+90, 108)
                bbox = draw.textbbox((0, 0), ki['name'], font=f_body)
                tw = bbox[2] - bbox[0]
                draw.text((kx + 58 - tw // 2, cy+214), ki['name'], fill='#ffffff', font=f_body)
        else:
            for j, ki in enumerate(klist[:3]):
                kx = cx + 20 + j * 82
                paste_icon(canvas, load_img(f"assets/home/kibo/tex_icon_pet_{ki['id']}.png"), kx+2, cy+102, 76)
                bbox = draw.textbbox((0, 0), ki['name'], font=f_small)
                tw = bbox[2] - bbox[0]
                draw.text((kx + 40 - tw // 2, cy+196), ki['name'], fill='#ffffff', font=f_small)
    else:
        # 照料 / 元素：照使用者原本推的寫（不硬塞奇波）
        rrect((cx+16, cy+68, cx+268, cy+262), 12, '#0f172a', col, 2)
        paste_icon(canvas, load_img(h['icon']), cx+86, cy+84, 108)
        draw.text((cx+34, cy+200), f'優先選「{cat}」', fill='#fef08a', font=f_body)
        draw.text((cx+34, cy+228), '等級最高奇波', fill='#ffffff', font=f_body)

    # Right: 技能區（金技能金框、紫技能紫框、藍技能藍框）
    sy = cy + 68
    skills = h.get('skills', [])
    box_h = 90 if len(skills) == 2 else 128
    for s in skills:
        lv = s.get('lv', 3)
        if lv >= 3:
            s_col, s_bg, s_tag = '#eab308', '#1f1a0a', '金技能'
        elif lv == 2:
            s_col, s_bg, s_tag = '#a855f7', '#1e1030', '紫技能'
        else:
            s_col, s_bg, s_tag = '#38bdf8', '#0c1f33', '備選'
        rrect((cx+282, sy, cx+726, sy+box_h), 12, s_bg, s_col, 2)
        paste_icon(canvas, load_img(s.get('img', '')), cx+292, sy + (box_h - 54)//2, 54)
        # Badge
        rrect((cx+356, sy+10, cx+434, sy+36), 6, s_col)
        draw.text((cx+364, sy+12), s_tag, fill='#0b1120', font=f_small)
        sname = s['name'].replace('（所有屬性皆可，1 隻）', '（全屬性，1隻）')
        draw.text((cx+444, sy+10), sname, fill='#ffffff', font=f_body)
        # Short description wrapped
        desc = s.get('desc', '')
        if len(desc) > 22:
            draw.text((cx+356, sy+44), desc[:22], fill='#f1f5f9', font=f_small)
            if box_h >= 90:
                draw.text((cx+356, sy+66), desc[22:44] + ('…' if len(desc)>44 else ''), fill='#f1f5f9', font=f_small)
        else:
            draw.text((cx+356, sy+46), desc, fill='#f1f5f9', font=f_small)
        sy += box_h + 10

    if len(skills) == 1:
        draw.text((cx+286, cy+220), f'• {h["pick"][:22]}', fill='#ffffff', font=f_body)

# === SECTION 2: 牧場鐵則（往下移至第二排全寬） ===
rrect((36, 1192, W-36, 1618), 18, '#131c2e', '#f97316', 2)
draw.text((64, 1210), '二、牧場配置鐵則：絕對不要放「幼年體」！', fill='#fb923c', font=f_h2)

# Left: 產量長條對比 + 操作防雷
rrect((64, 1260, 1180, 1440), 14, '#1e293b', '#64748b', 2)
draw.text((88, 1272), '每日單隻產量對比（放錯幼年體直接少掉 1/3 產量！）', fill='#ffffff', font=f_h3)
draw.text((88, 1318), '幼年體', fill='#fca5a5', font=f_h3)
rrect((186, 1318, 186+540, 1356), 10, '#7f1d1d', '#ef4444', 2)
draw.text((186+558, 1320), '80 個/天 (-33%)', fill='#fecaca', font=f_h3)
draw.text((88, 1378), '成年體', fill='#86efac', font=f_h3)
rrect((186, 1378, 186+810, 1416), 10, '#14532d', '#22c55e', 2)
draw.text((186+590, 1380), '120 個/天 (推薦)', fill='#ffffff', font=f_h3)

rrect((64, 1456, 1180, 1598), 14, '#1e293b', '#64748b', 2)
draw.text((88, 1468), '必記操作與防雷技巧', fill='#4ade80', font=f_h3)
draw.text((88, 1502), '• 每日看板優先挑「弗利斯城邦」→ 解鎖靈角擺飾、軟絨圍巾  ｜  • 建築減法：製革/紡織各留1座，煉金台拆掉', fill='#ffffff', font=f_small)
draw.text((88, 1532), '• 領蛋跳動畫：人在家園外點家園中樞領取，一鍵跳過動畫  ｜  • 防罷工：千萬不要在家園裡下線（先傳回大地圖）', fill='#ffffff', font=f_small)
draw.text((88, 1562), '• 清單排序：礦場/林果園/祭壇收起重放，手動加工台會置頂  ｜  • 牧場內記得派照料奇波提升產出效率', fill='#ffffff', font=f_small)

# Right: 4 隻牧場賺錢主力頭像
draw.text((1210, 1260), '牧場空位首推賺錢主力（強化素材各×3，空位塞這 4 隻）', fill='#fde047', font=f_h3)
ranch_pets = [
    ('森境鹿', 500209, '靈獸之角 / 軟絨'),
    ('加杜', 500134, '靈角 / 軟絨 / 醇奶'),
    ('炎灼角羊', 500039, '高價角絨素材'),
    ('風翼獅鷲', 500056, '產蛋＋高價素材'),
]
rx = 1210
for pname, pid, pdesc in ranch_pets:
    rrect((rx, 1304, rx+272, 1598), 14, '#1e293b', '#eab308', 2)
    rrect((rx+36, 1320, rx+236, 1520), 14, '#0f172a', '#64748b', 2)
    paste_icon(canvas, load_img(f'assets/home/kibo/tex_icon_pet_{pid}.png'), rx+42, 1326, 188)
    bbox = draw.textbbox((0, 0), pname, font=f_h3)
    tw = bbox[2] - bbox[0]
    draw.text((rx + 136 - tw // 2, 1528), pname, fill='#ffffff', font=f_h3)
    bbox2 = draw.textbbox((0, 0), pdesc, font=f_small)
    tw2 = bbox2[2] - bbox2[0]
    draw.text((rx + 136 - tw2 // 2, 1562), pdesc, fill='#fef08a', font=f_small)
    rx += 290

# === SECTION 3 & 4: 種田料理 + 商店兌換 ===
rrect((36, 1640, 1210, H-28), 18, '#131c2e', '#eab308', 2)
draw.text((64, 1656), '三、種田優先級 ＋ 料理「一吃三賣」與加工品變現', fill='#fde047', font=f_h2)
rrect((64, 1704, 622, H-48), 12, '#1e293b', '#64748b', 1)
draw.text((82, 1716), '每日買滿全種（5 主力＋高麗菜）', fill='#fde047', font=f_h3)
cl = [
    'T0 金麥(買滿250)：1星做波波餅養全場',
    'T1 新月薯(馬鈴薯) ＋ 派派種子',
    'T2 紅茄(100) ＋ 狼椒(100)',
    'T3 玉米(150) ＋ 高麗菜(每日約30顆)',
    '• 雲綿/月麻不必種；栗栗花果樹要買',
    '• 白天丟1星進小屋，睡前丟高星過夜',
    '• 每週找呱呱買便宜的白糖和鹽備用',
]
y = 1756
for ln in cl:
    draw.text((82, y), ln, fill='#ffffff', font=f_small)
    y += 42

rrect((638, 1704, 1188, H-48), 12, '#1e293b', '#64748b', 1)
draw.text((656, 1716), '料理＆加工品（優先高品質，+35%賣）', fill='#fbbf24', font=f_h3)
kl = [
    '• 餵食唯一：小份波波餅（金麥養全場）',
    '• 賣錢①：暖洋洋燉菜（最高性價比）',
    '• 賣錢②：金麥腿扒千層（與燉菜佔6成）',
    '• 賣錢③：珍珠薯泥（消耗醇厚的奶）',
    '• 餘料消化：跑得快/新月燉肉/金麥麵包',
    '• 加工首選：【金】旋轉小馬音樂盒',
    '• 避坑彩蛋：璐璐卡愛心藥膳(飽食反降)',
]
y = 1756
for ln in kl:
    draw.text((656, y), ln, fill='#ffffff', font=f_small)
    y += 42

rrect((1234, 1640, W-36, H-28), 18, '#131c2e', '#a855f7', 2)
draw.text((1262, 1656), '四、每週家園商店兌換優先級（上限 1,000 萬）', fill='#d8b4fe', font=f_h2)
tiers = [
    ('S 必買', '原初水滴、幻彩星結卡(必出特殊)、織造圖譜、追憶絲緒', '#ef4444'),
    ('A 換滿', '角色好感禮物(好感6送專屬奇波)、星語果、潛能訓練補給', '#f97316'),
    ('B 依需', '角色/武器養成材料(50等全買約500萬，55等再+200萬)', '#3b82f6'),
    ('C 餘裕', '奇波蛋(性價比低，有餘裕再買)；珍貴記憶可做滿抽', '#64748b'),
    ('避 坑', '家園圖騰每種買1個擺著就好！升10級才+2%屬傷極耗幣', '#eab308'),
]
ty = 1706
for tag, desc, col in tiers:
    rrect((1262, ty, W-64, ty+64), 10, '#1e293b', col, 2)
    rrect((1272, ty+10, 1372, ty+54), 8, col)
    draw.text((1284, ty+19), tag, fill='#0b1120', font=f_tag)
    draw.text((1388, ty+19), desc, fill='#ffffff', font=f_small)
    ty += 72

# 額外存一份到本機其他位置（選用）：scripts/local_paths.json 的 home_chart_extra_copy，此檔不上傳
_lp = root / 'scripts' / 'local_paths.json'
_extra = json.loads(_lp.read_text('utf-8')).get('home_chart_extra_copy') if _lp.exists() else None
out_site = root / 'assets' / 'home' / 'home_placement_hd.png'
if _extra:
    canvas.convert('RGB').save(pathlib.Path(_extra), format='PNG', compress_level=6)
canvas.convert('RGB').save(out_site, format='PNG', compress_level=6)
print('Saved:', out_site, out_site.stat().st_size, 'bytes')
