# 《藍色星原：旅謠》奇波圖鑑（Azur Promilia Kibo Pokedex）

線上圖鑑網址：https://solaarcher.github.io/kibo-pokedex/

## 功能特色
- 完整 66 條奇波進化鏈（附頭像、編號、官方屬性圓形圖標與對應配色）
- 稀有奇波分類篩選：
  - 💖 **好感度 6 取得**（全部 12 位角色專屬奇波去背圖）
  - 🥚 **只能孵蛋**（恆光之蛋自選、閃耀奇波蛋、冰鱗之蛋）
  - 🛒 **需先買道具進化**
  - 📖 **主線贈送**
  - 👑 **傳說與每週限次稀有奇波**
- 即時搜尋（名稱、編號、屬性）與瀏覽器本地收集打勾紀錄

## 專案結構
- `index.html`：獨立單檔互動式圖鑑網頁（GitHub Pages 直接發佈）
- `data/`：圖鑑資料檔（`kibo_chains.json`、`extra_kibos.json`、`elem_icons.json`）
- `scripts/`：圖鑑生成腳本（`build_html_pokedex.py`）
