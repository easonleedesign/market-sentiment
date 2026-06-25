"""
資料抓取：美股 + 台股各情緒指標。
設計原則：
  - 每個 fetcher 都包 try/except，單一來源掛掉不影響其他指標。
  - 對「欄位名不確定」的官方 API，找不到對應 key 時會把可用 keys 印出來，方便你回 config 改對應。
回傳統一格式：dict（指標名 -> 值），抓不到的給 None。
"""

import csv
import io
import os
import requests

import config as C


def _get_json(url, params=None):
    r = requests.get(url, headers=C.HEADERS, params=params, timeout=C.TIMEOUT)
    r.raise_for_status()
    return r.json()


def _latest_row(rows, date_field=None):
    """官方 OpenAPI 多半回傳 list[dict]，最新資料通常在最後一筆；保險起見可用日期排序。"""
    if not rows:
        return {}
    if date_field and date_field in rows[0]:
        rows = sorted(rows, key=lambda x: x.get(date_field, ""))
    return rows[-1]


def _pick(row, key, label):
    """取值；若 key 不存在，印出可用欄位協助你回去改 config 的欄位對應。"""
    if key in row:
        return row[key]
    print(f"  [!] 找不到欄位 '{key}'（{label}）。可用欄位：{list(row.keys())}")
    return None


# ════════════════════════════════════════════════════════════
# 美股
# ════════════════════════════════════════════════════════════
def fetch_cnn_fear_greed():
    try:
        d = _get_json(C.CNN_FG_URL)
        fg = d["fear_and_greed"]
        return {
            "cnn_fg_score": round(float(fg["score"]), 1),
            "cnn_fg_rating": fg.get("rating"),
            "cnn_fg_prev_close": round(float(fg.get("previous_close", 0)), 1),
        }
    except Exception as e:
        print(f"  [x] CNN F&G 失敗：{e}")
        return {"cnn_fg_score": None, "cnn_fg_rating": None, "cnn_fg_prev_close": None}


def _stooq_quote(symbol):
    """stooq CSV：回傳 (close, prev_close 由呼叫端另算)。這裡只取最新收盤。"""
    url = C.STOOQ_CSV.format(sym=symbol)
    r = requests.get(url, headers=C.HEADERS, timeout=C.TIMEOUT)
    r.raise_for_status()
    reader = csv.DictReader(io.StringIO(r.text))
    row = next(reader, None)
    if not row or row.get("Close") in (None, "N/D", ""):
        return None
    return float(row["Close"])


def fetch_us_quotes():
    out = {}
    for name, sym in C.US_QUOTES.items():
        try:
            out[name.lower()] = _stooq_quote(sym)
        except Exception as e:
            print(f"  [x] {name} 失敗：{e}")
            out[name.lower()] = None
    return out


def fetch_fred_hy_spread():
    key = os.environ.get("FRED_API_KEY", C.FRED_API_KEY)
    if not key:
        return {"hy_spread": None}
    try:
        url = "https://api.stlouisfed.org/fred/series/observations"
        params = {
            "series_id": C.FRED_SERIES["HY_SPREAD"],
            "api_key": key, "file_type": "json",
            "sort_order": "desc", "limit": 1,
        }
        d = _get_json(url, params)
        val = d["observations"][0]["value"]
        return {"hy_spread": None if val == "." else float(val)}
    except Exception as e:
        print(f"  [x] FRED HY spread 失敗：{e}")
        return {"hy_spread": None}


# ════════════════════════════════════════════════════════════
# 台股
# ════════════════════════════════════════════════════════════
def fetch_tw_put_call():
    try:
        rows = _get_json(C.TAIFEX_BASE + C.TAIFEX_ENDPOINTS["put_call_ratio"])
        row = _latest_row(rows, C.PC_FIELD_DATE)
        oi = _pick(row, C.PC_FIELD_OI_RATIO, "P/C 未平倉比")
        vol = _pick(row, C.PC_FIELD_VOL_RATIO, "P/C 成交量比")
        to_f = lambda x: None if x is None else float(str(x).replace("%", "").replace(",", ""))
        return {
            "tw_pc_oi_ratio": to_f(oi),
            "tw_pc_vol_ratio": to_f(vol),
            "tw_pc_date": row.get(C.PC_FIELD_DATE),
        }
    except Exception as e:
        print(f"  [x] 台指 Put/Call 失敗：{e}")
        return {"tw_pc_oi_ratio": None, "tw_pc_vol_ratio": None, "tw_pc_date": None}


def fetch_tw_foreign_futures():
    """外資台指期未平倉淨額（口數）。回傳資料量大，這裡只示範取最新一日、外資那筆。"""
    try:
        rows = _get_json(C.TAIFEX_BASE + C.TAIFEX_ENDPOINTS["inst_futures"])
        if not rows:
            return {"tw_foreign_fut_net_oi": None}
        # 第一次跑請看印出的欄位，挑出「身分別=外資」「商品=臺股期貨」「未平倉淨額口數」對應 key  # VERIFY
        print(f"  [i] 外資期貨樣本欄位：{list(rows[0].keys())}")
        return {"tw_foreign_fut_net_oi": None, "_inst_fut_raw_sample": rows[0]}
    except Exception as e:
        print(f"  [x] 外資期貨未平倉失敗：{e}")
        return {"tw_foreign_fut_net_oi": None}


def fetch_tw_institutional():
    """三大法人買賣超（集中市場）。"""
    try:
        rows = _get_json(C.TWSE_BASE + C.TWSE_ENDPOINTS["inst_invest"])
        if rows:
            print(f"  [i] 三大法人樣本欄位：{list(rows[0].keys())}")  # VERIFY 後改成實際取值
        return {"tw_inst_raw": rows[-1] if rows else None}
    except Exception as e:
        print(f"  [x] 三大法人失敗：{e}")
        return {"tw_inst_raw": None}


def fetch_tw_margin():
    """融資融券餘額。"""
    try:
        rows = _get_json(C.TWSE_BASE + C.TWSE_ENDPOINTS["margin"])
        if rows:
            print(f"  [i] 融資融券樣本欄位：{list(rows[0].keys())}")  # VERIFY
        return {"tw_margin_raw": rows[-1] if rows else None}
    except Exception as e:
        print(f"  [x] 融資融券失敗：{e}")
        return {"tw_margin_raw": None}


def collect_all():
    print("抓取美股指標 ...")
    us = {}
    us.update(fetch_cnn_fear_greed())
    us.update(fetch_us_quotes())
    us.update(fetch_fred_hy_spread())

    print("抓取台股指標 ...")
    tw = {}
    tw.update(fetch_tw_put_call())
    tw.update(fetch_tw_foreign_futures())
    tw.update(fetch_tw_institutional())
    tw.update(fetch_tw_margin())

    return us, tw
