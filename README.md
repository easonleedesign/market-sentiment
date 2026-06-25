# 市場情緒追蹤器（美股 + 台股）

每日自動抓取美股與台股情緒指標，寫進 Google Sheets 留歷史，並推 Slack（可設定只在踩門檻時才推）。架構沿用 GitHub Actions 排程，零伺服器。

## 追蹤的指標

**美股**
- CNN Fear & Greed Index（綜合 0–100，含 7 個子項）
- VIX / VVIX / SPX（stooq，免金鑰）
- 高收益債利差 HY spread（FRED，選用，需免費 key）

**台股**
- 台指選擇權 Put/Call 比（成交量比 + 未平倉量比）— 期交所 OpenAPI
- 外資台指期未平倉淨額 — 期交所三大法人
- 三大法人買賣超 — 證交所 OpenAPI
- 融資融券餘額 — 證交所 OpenAPI

## 資料來源（皆官方開放 API）
- 期交所：`https://openapi.taifex.com.tw/v1`（端點清單見 `https://openapi.taifex.com.tw/`）
- 證交所：`https://openapi.twse.com.tw/v1`
- CNN F&G：`https://production.dataviz.cnn.io/index/fearandgreed/graphdata`（非官方但長期穩定）
- stooq：VIX/指數 CSV
- FRED：HY spread（選用）

## 快速開始
```bash
pip install -r requirements.txt
# 本機測試（沒設 Slack/Sheets 也能跑，會把訊息印在終端機）
python main.py
```

## 部署到 GitHub Actions
在 repo 的 Settings → Secrets and variables → Actions 設三個 secret：
- `SLACK_WEBHOOK_URL`：Slack incoming webhook
- `GSHEET_SA_JSON`：Google service account 的 JSON（整段貼上）
- `FRED_API_KEY`：選用，沒有就留空

Google Sheets 端記得把試算表（名稱對應 `config.GSHEET_NAME`）分享給 service account 的 email（編輯權限）。

排程預設台股收盤後（08:00 UTC）+ 美股收盤後（22:30 UTC）各跑一次，週一至週五。想只在警示時推播，把 workflow 裡的 `python main.py` 改成 `python main.py --alert-only`。

## 第一次跑要做的欄位對應（重要）
台指 Put/Call 跟證交所那幾個端點的 JSON 欄位名，第一次執行時程式會把實際的 `keys` 印出來（標 `[i]` 或 `[!]` 的行）。對照後回 `config.py` 把標 `# VERIFY` 的欄位名改成實際的，外資期貨/三大法人/融資融券的取值邏輯也在 `fetchers.py` 對應函式補上即可。CNN F&G、VIX、Put/Call 主體已可直接用。

## 門檻設定
全部集中在 `config.py` 的 `THRESHOLDS`，預設：F&G ≤25 極度恐慌、≥75 極度貪婪、VIX >25、台指 P/C 未平倉比 >100% 偏避險、<60% 偏樂觀。依你自己的策略調。

## 後續
- 要把這層換成你既有的 MySQL：改 `outputs.save_to_sheets` 即可，fetcher 不用動。
- 想回測情緒 vs 隔日報酬：直接從 Sheets 拉 DataFrame 對齊大盤收盤。
