"""
資料抓取：美股 + 台股各情緒指標。
設計原則：
  - 每個 fetcher 都包 try/except，單一來源掛掉不影響其他指標。
  - 對「欄位名不確定」的官方 API，找不到對應 key 時會把可用 keys 印出來，方便你回 config 改對應。
回傳統一格式：dict（指標名 -> 值），抓不到的給 None。
"""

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


# ════════════════════════════════════════════════════════════
# 美股
# ════════════════════════════════════════════════════════════
def fetch_cnn_fear_greed():
    try:
        d = _get_json(C.CNN_FG_URL)
        fg = d["fear_and_greed"]
        # VIX 就在同一包裡：market_volatility_vix.data 最後一筆
        vix = None
        vix_data = d.get("market_volatility_vix", {}).get("data", [])
        if vix_data:
            vix = round(float(vix_data[-1]["y"]), 2)
        return {
            "cnn_fg_score": round(float(fg["score"]), 1),
            "cnn_fg_rating": fg.get("rating"),
            "cnn_fg_prev_close": round(float(fg.get("previous_close", 0)), 1),
            "vix": vix,
        }
    except Exception as e:
        print(f"  [x] CNN F&G 失敗：{e}")
        return {"cnn_fg_score": None, "cnn_fg_rating": None,
                "cnn_fg_prev_close": None, "vix": None}


def _to_num(x):
    """把 '1,234' / '12.3%' / '--' 之類轉成 float，失敗回 None。"""
    if x is None:
        return None
    s = str(x).replace(",", "").replace("%", "").strip()
    if s in ("", "--", "-", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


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
        return {
            "tw_pc_oi_ratio": _to_num(row.get(C.PC_FIELD_OI_RATIO)),
            "tw_pc_vol_ratio": _to_num(row.get(C.PC_FIELD_VOL_RATIO)),
            "tw_put_oi": _to_num(row.get("PutOI")),
            "tw_call_oi": _to_num(row.get("CallOI")),
            "tw_pc_date": row.get(C.PC_FIELD_DATE),
        }
    except Exception as e:
        print(f"  [x] 台指 Put/Call 失敗：{e}")
        return {"tw_pc_oi_ratio": None, "tw_pc_vol_ratio": None,
                "tw_put_oi": None, "tw_call_oi": None, "tw_pc_date": None}


def fetch_tw_foreign_futures():
    """外資台指期(TX)未平倉淨額（口數），正值=淨多、負值=淨空。"""
    try:
        rows = _get_json(C.TAIFEX_BASE + C.TAIFEX_ENDPOINTS["inst_futures"])
        if not rows:
            return {"tw_foreign_fut_net_oi": None}
        latest_date = max(r.get("Date", "") for r in rows)
        # 篩：最新日 + 臺股期貨 + 外資身份別
        cand = [r for r in rows
                if r.get("Date") == latest_date
                and r.get("ContractCode", "").strip() == C.TW_FUT_CONTRACT
                and C.TW_FOREIGN_KEYWORD in r.get("Item", "")]
        if not cand:
            combos = sorted({(r.get("ContractCode"), r.get("Item")) for r in rows
                             if r.get("Date") == latest_date})
            print(f"  [!] 沒對到外資 TX，當日 (ContractCode, Item) 組合：{combos}")
            return {"tw_foreign_fut_net_oi": None}
        net = _to_num(cand[0].get("OpenInterest(Net)"))
        return {"tw_foreign_fut_net_oi": net, "tw_fut_date": latest_date}
    except Exception as e:
        print(f"  [x] 外資期貨未平倉失敗：{e}")
        return {"tw_foreign_fut_net_oi": None}


def fetch_tw_institutional():
    """三大法人買賣金額統計表（市場合計），取外資買賣差額（億元）。"""
    try:
        rows = _get_json(C.TWSE_BASE + C.TWSE_ENDPOINTS["inst_invest"])
        if not rows:
            return {"tw_foreign_net_twd": None}
        # 找單位名稱含「外資」的列，取「買賣差額」。欄位名第一次跑會印出來核對。
        name_key = next((k for k in rows[0] if "單位" in k or "name" in k.lower()), None)
        diff_key = next((k for k in rows[0] if "差額" in k or "diff" in k.lower()), None)
        if not (name_key and diff_key):
            print(f"  [!] 三大法人欄位待對應：{list(rows[0].keys())}")
            return {"tw_foreign_net_twd": None}
        foreign = next((r for r in rows
                        if "外資" in str(r.get(name_key, ""))
                        and "陸資" in str(r.get(name_key, ""))), None) \
            or next((r for r in rows if "外資" in str(r.get(name_key, ""))), None)
        net = _to_num(foreign.get(diff_key)) if foreign else None
        # 元 → 億元，方便閱讀
        net_yi = round(net / 1e8, 2) if net is not None else None
        return {"tw_foreign_net_twd": net_yi}
    except Exception as e:
        print(f"  [x] 三大法人失敗：{e}")
        return {"tw_foreign_net_twd": None}


def fetch_tw_margin():
    """融資融券：逐檔加總「融資今日餘額」當作市場融資餘額（散戶槓桿熱度）。"""
    try:
        rows = _get_json(C.TWSE_BASE + C.TWSE_ENDPOINTS["margin"])
        if not rows:
            return {"tw_margin_balance": None}
        bal_key = next((k for k in rows[0] if "融資今日餘額" in k), None)
        if not bal_key:
            print(f"  [!] 融資融券欄位待對應：{list(rows[0].keys())}")
            return {"tw_margin_balance": None}
        total = sum(_to_num(r.get(bal_key)) or 0 for r in rows)
        return {"tw_margin_balance": round(total)}
    except Exception as e:
        print(f"  [x] 融資融券失敗：{e}")
        return {"tw_margin_balance": None}


def collect_all():
    print("抓取美股指標 ...")
    us = {}
    us.update(fetch_cnn_fear_greed())   # 含 VIX
    us.update(fetch_fred_hy_spread())

    print("抓取台股指標 ...")
    tw = {}
    tw.update(fetch_tw_put_call())
    tw.update(fetch_tw_foreign_futures())
    tw.update(fetch_tw_institutional())
    tw.update(fetch_tw_margin())

    return us, tw
