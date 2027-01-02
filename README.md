# 日本機票每日價格追蹤（2027/4/25 夜–5/3）

每天台灣時間約 10:00，自動查兩條路線的最低直飛來回總價，記到 `data/prices.csv`，並畫成折線圖。

![每日價格](docs/chart.png)

互動版網頁（點折線可看每天的航班明細）在 `docs/index.html`。開啟 GitHub Pages 後，可以用手機瀏覽器打開網址，再選「加入主畫面」，就能像 app 一樣使用。

## 查詢條件

| 項目 | 設定 |
|---|---|
| 路線 | 名古屋進出（NGO）、名古屋進小松出（NGO → KMQ） |
| 台灣機場 | 桃園 TPE、松山 TSA 都查 |
| 去程 | 台灣起飛 2027-04-25 22:00 至 2027-04-26 11:59（跨兩天，分兩個時段查） |
| 回程 | 2027-05-03，日本起飛 12:00 以後，且當晚 23:59 前抵達台灣 |
| 旅客 | 2 位成人，只要直飛 |
| 行李 | 每人 1 件托運＋1 件登機。廉航（虎航 IT、樂桃 MM 等）另加托運費，金額在 `config.json`，是估計值，請到官網試訂確認後修改 |

## 運作方式

1. `fetch_prices.py` 透過 [SerpApi Google Flights API](https://serpapi.com/google-flights-api) 查 Google Flights（合法付費 API，不直接爬 Google）。
2. 每個去程時段（4/25 夜、4/26 上午）先各用一次單程查詢，找出台灣飛名古屋的直飛。來回路線只在該時段有直飛時才查來回票，再對最便宜的幾個去程查回程，算出「票價＋廉航行李費」最低的組合。名古屋進小松出是兩張單程票相加：去程直接用時段查詢的結果，回程另查一次。平常每天約 6 次查詢，一個月約 186 次，在 SerpApi 免費方案每月 250 次內；額度剩不到 15 次時會自動略過回程追查。
3. `make_chart.py` 產生 `docs/index.html` 和 `docs/chart.png`。
4. GitHub Actions（`.github/workflows/daily.yml`）每天 UTC 02:00 執行並把結果存回儲存庫。

## 設定步驟

1. 到 [serpapi.com](https://serpapi.com/) 註冊免費帳號，複製 API key。
2. 在 GitHub 儲存庫 Settings → Secrets and variables → Actions → New repository secret，名稱 `SERPAPI_KEY`，值貼上 key。
3. 到 Actions 頁面，選「每日機票價格」→ Run workflow，手動跑第一次確認正常。

## 手機使用（GitHub Pages）

1. 儲存庫 Settings → Pages → Source 選 Deploy from a branch，Branch 選 `main`、資料夾選 `/docs`，按 Save。
2. 幾分鐘後網址是 `https://<帳號>.github.io/japan-fare-tracker/`。
3. iPhone：用 Safari 開啟 → 分享 → 加入主畫面。Android：用 Chrome 開啟 → 選單 → 加到主畫面。

免費帳號的 GitHub Pages 只能用在公開儲存庫。公開後別人看得到程式和價格紀錄，但 SerpApi key 存在 secret 裡，不會公開。

## 本機測試（不連網）

```bash
MOCK_DIR=tests/mock python fetch_prices.py   # 用假資料測試，會寫入 data/prices.csv，測完請刪掉
python make_chart.py
```

## 限制

- Google Flights 顯示的價格會隨查詢地區、幣別略有差異，與航空公司官網可能不同；買票前請到官網確認。
- 廉航行李費是固定估計值，實際依日期與購買時點浮動。
- 富山進出自 2026-12-28 起停止追蹤：華航把 4/26 去程改為 13:30 起飛，不符合中午前出發的條件。舊價格仍保留在 `data/prices.csv`。
- GitHub 的排程常延遲數分鐘到半小時。
