"""
設定檔：資料端點、欄位對應、警示門檻。
所有「需要你確認」的地方都標了 # VERIFY，第一次跑起來後對照印出的 keys 調整即可。
"""

HEADERS = {"User-Agent": "Mozilla/5.0 (sentiment-tracker)"}
TIMEOUT = 15  # 秒

# ────────────────────────────────────────────────────────────
# 美股資料來源
# ────────────────────────────────────────────────────────────
CNN_FG_URL = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"

# 用 stooq 抓 VIX / 指數（免金鑰、CSV、CI 友善）
STOOQ_CSV = "https://stooq.com/q/l/?s={sym}&f=sd2t2ohlcv&h&e=csv"
US_QUOTES = {
    "VIX": "^vix",      # 恐慌指數
    "VVIX": "^vvix",    # VIX 的波動率（可留可拿掉）
    "SPX": "^spx",      # 大盤，算與 50/200MA 的關係用
}

# 高收益債利差（避險情緒硬指標），需免費 FRED API key；沒填就自動跳過
FRED_API_KEY = ""  # 可改用環境變數 FRED_API_KEY 覆寫
FRED_SERIES = {"HY_SPREAD": "BAMLH0A0HYM2"}

# ────────────────────────────────────────────────────────────
# 台股資料來源（端點皆已確認為官方 OpenAPI 真實路徑）
# ────────────────────────────────────────────────────────────
TAIFEX_BASE = "https://openapi.taifex.com.tw/v1"
TAIFEX_ENDPOINTS = {
    "put_call_ratio": "/PutCallRatio",  # 臺指選擇權 Put/Call 比
    # 三大法人-區分各期貨契約-依日期（抓外資台指期未平倉淨額）
    "inst_futures": "/MarketDataOfMajorInstitutionalTradersDetailsOfFuturesContractsBytheDate",
}

TWSE_BASE = "https://openapi.twse.com.tw/v1"
TWSE_ENDPOINTS = {
    "inst_invest": "/exchangeReport/BFI82U",   # 三大法人買賣金額統計表  # VERIFY
    "margin": "/exchangeReport/MI_MARGN",       # 融資融券餘額            # VERIFY
}

# Put/Call 回傳欄位名（第一次跑會 dump keys，對照後改這裡）            # VERIFY
PC_FIELD_OI_RATIO = "PutCallRatioOfOI"   # 未平倉量 P/C 比（%）
PC_FIELD_VOL_RATIO = "PutCallRatioOfTradingVolume"  # 成交量 P/C 比（%）
PC_FIELD_DATE = "Date"

# ────────────────────────────────────────────────────────────
# 警示門檻：只有踩到才會在 Slack 標紅，平常只進 Sheets + 一行摘要
# ────────────────────────────────────────────────────────────
THRESHOLDS = {
    "cnn_fg_extreme_fear": 25,    # F&G <= 25 → 極度恐慌
    "cnn_fg_extreme_greed": 75,   # F&G >= 75 → 極度貪婪
    "vix_spike_pct": 15,          # VIX 單日跳升 > 15%
    "vix_high": 25,               # VIX 絕對值 > 25
    "tw_pc_oi_high": 100,         # 台指 P/C 未平倉比 > 100% → 偏避險/見底訊號
    "tw_pc_oi_low": 60,           # < 60% → 偏樂觀/過熱
}

# Google Sheets
GSHEET_NAME = "market-sentiment"   # 試算表名稱
GSHEET_TAB_US = "US"
GSHEET_TAB_TW = "TW"
