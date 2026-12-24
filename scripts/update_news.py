# 更新首頁「最新消息」：用瀏覽器打開官網消息頁，讀取頁面自己載入的最新列表，寫成 data/news.json
# 由 .github/workflows/news.yml 定時執行。讀不到或內容不完整就直接報錯結束，網站保留上一次的消息
import json
import os
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright

NEWS_PAGE = "https://azurpromilia.jimi-global.com/home/news/"
LIST_PATH = "/announce/web/announcement/pagelatestlist"
TYPES = {"news": "新聞", "notice": "公告", "activity": "活動"}   # 官網消息頁的分類
TITLE_PREFIX = "《藍色星原：旅謠》"   # 每則標題都有，卡片上省略
SHOWN = 5   # 首頁一排五張，也是官網一頁的則數
TAIPEI = timezone(timedelta(hours=8))
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "news.json")

with sync_playwright() as p:
    browser = p.chromium.launch(channel=os.environ["NEWS_BROWSER"])   # 用電腦上已安裝的瀏覽器：chrome 或 msedge
    page = browser.new_page(locale="zh-TW")
    with page.expect_response(lambda r: LIST_PATH in r.url and r.request.method == "GET") as info:
        page.goto(NEWS_PAGE)
    rows = info.value.json()["data"]["rows"]
    browser.close()

if len(rows) < SHOWN:
    raise SystemExit(f"官網只回傳 {len(rows)} 則消息，不更新")

items = [{
    "id": r["id"],
    "title": r["title"].removeprefix(TITLE_PREFIX),
    "type": TYPES[r["type"]],
    "date": datetime.fromtimestamp(r["startTime"] / 1000, TAIPEI).strftime("%Y-%m-%d"),
    "img": r["pcCoverImageUrl"],
} for r in rows[:SHOWN]]

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"items": items}, f, ensure_ascii=False, indent=1)
    f.write("\n")
print("消息", [(i["date"], i["title"]) for i in items])
