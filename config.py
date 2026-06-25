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

# VIX 直接從 CNN F&G 那包 JSON 取（裡面就有，免再打第二個來源）
# CNN JSON 的 market_volatility_vix.data 最後一筆 y 就是當前 VIX 值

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
    "inst_invest": "/fund/BFI82U",              # 三大法人買賣金額統計表（市場合計）
    "margin": "/exchangeReport/MI_MARGN",       # 融資融券餘額（逐檔個股）
}

# 外資台指期未平倉：用 ContractCode 篩商品、Item 篩身份別
TW_FUT_CONTRACT = "TX"        # 臺股期貨
TW_FOREIGN_KEYWORD = "外資"   # Item 身份別關鍵字

# Put/Call 回傳欄位名（已對照實際 API 回應）
PC_FIELD_OI_RATIO = "PutCallOIRatio%"        # 未平倉量 P/C 比（%）
PC_FIELD_VOL_RATIO = "PutCallVolumeRatio%"   # 成交量 P/C 比（%）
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
