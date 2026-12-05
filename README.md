# 《藍色星原：旅謠》圖鑑與養成攻略（Azur Promilia Guide & Kibo Pokedex）

線上攻略網址：https://solaarcher.github.io/kibo-pokedex/

## 功能特色
- **📖 奇波圖鑑**：
  - 完整 66 條奇波進化鏈（附頭像、編號、官方屬性圓形圖標與對應配色）
  - 稀有奇波分類篩選：
    - 💖 **好感度 6 取得**（全部 12 位角色專屬奇波去背圖）
    - 🥚 **只能孵蛋**（恆光之蛋自選、閃耀奇波蛋、冰鱗之蛋）
    - 🛒 **需先買道具進化**
    - 📖 **主線贈送**
    - 👑 **傳說與每週限次稀有奇波**
  - 即時搜尋（名稱、編號、屬性）
- **🏡 家園放置推薦**：
  - 整理 9 大工作類別（燃火、伐木、耕種、採礦、鍛造、手工、元素、澆水、照料）的放置人數、挑選原則、所需技能卡與推薦奇波
  - 支援即時搜尋類別、技能與奇波名稱

## 專案結構
- `index.html`：獨立單檔互動式攻略與圖鑑網頁（GitHub Pages 直接發佈）
- `data/`：資料檔（`kibo_chains.json`、`extra_kibos.json`、`elem_icons.json`、`home_guide.json`）
- `scripts/`：網頁生成腳本（`build_html_pokedex.py`）
