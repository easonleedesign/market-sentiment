"""
設定檔：資料端點、欄位對應、警示門檻。
所有「需要你確認」的地方都標了 # VERIFY，第一次跑起來後對照印出的 keys 調整即可。
"""

HEADERS = {"User-Agent": "Mozilla/5.0 (sentiment-tracker)"}
TIMEOUT = 20  # 秒（證交所偶爾較慢，留寬一點）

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
TWSE_MARGIN = "/exchangeReport/MI_MARGN"   # 融資融券餘額（逐檔個股，可加總）
# 三大法人買賣金額：OpenAPI 的 /fund/BFI82U 回的不是 JSON，改用證交所官網 endpoint
# （吃 date 參數、回 fields/data 格式，收盤後即有當日資料）
TWSE_BFI82U = "https://www.twse.com.tw/rwd/zh/fund/BFI82U"

# 外資台指期未平倉：API 的 ContractCode 是中文品名、Item 身份別是「外資及陸資」
TW_FUT_CONTRACT = "臺股期貨"   # 主臺指期（精確比對以排除小型/微型）
TW_FOREIGN_KEYWORD = "外資"    # 比對 Item（會對到「外資及陸資」）

# Put/Call 回傳欄位名（已對照實際 API 回應）
PC_FIELD_OI_RATIO = "PutCallOIRatio%"        # 未平倉量 P/C 比（%）
PC_FIELD_VOL_RATIO = "PutCallVolumeRatio%"   # 成交量 P/C 比（%）
PC_FIELD_DATE = "Date"

# ────────────────────────────────────────────────────────────
# 警示門檻（順勢 + 中等敏感度）
# 順勢邏輯：重點在「轉折/動能」而非絕對水位，多數靠日變化偵測
# ────────────────────────────────────────────────────────────
THRESHOLDS = {
    "cnn_fg_extreme_fear": 25,    # F&G <=25：空方動能強，弱勢延續（順勢者別接刀）
    "cnn_fg_extreme_greed": 75,   # F&G >=75：多頭動能強，順勢做多環境（留意過熱）
    "cnn_fg_daily_move": 8,       # F&G 單日變動 >=8 → 情緒動能轉向
    "vix_spike_pct": 15,          # VIX 單日 +15% → 波動率急拉，慎防變盤/趨勢加速
    "vix_high": 28,               # VIX 絕對值警戒（中等敏感度，比預設略放寬）
    # 外資台指期未平倉「翻多/翻空」由 sign flip 偵測，是順勢最核心的變盤訊號
}

# Google Sheets
GSHEET_NAME = "market-sentiment"   # 試算表名稱
GSHEET_TAB_US = "US"
GSHEET_TAB_TW = "TW"
