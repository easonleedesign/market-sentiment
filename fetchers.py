"""
資料抓取：美股 + 台股各情緒指標。
設計原則：
  - 每個 fetcher 都包 try/except，單一來源掛掉不影響其他指標。
  - 對「欄位名不確定」的官方 API，找不到對應 key 時會把可用 keys 印出來，方便你回 config 改對應。
回傳統一格式：dict（指標名 -> 值），抓不到的給 None。
"""

import datetime as dt
import os
import time
import requests
import urllib3

import config as C

# 證交所官網 API 偶有 SSL 憑證鏈問題，對它單獨關 verify，順手關掉警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _get_json(url, params=None, verify=True, retries=2):
    """帶重試：證交所 host 偶發逾時，連線類錯誤退避後重試。"""
    last = None
    for attempt in range(retries + 1):
        try:
            r = requests.get(url, headers=C.HEADERS, params=params,
                             timeout=C.TIMEOUT, verify=verify)
            r.raise_for_status()
            return r.json()
        except requests.exceptions.RequestException as e:
            last = e
            if attempt < retries:
                time.sleep(2 * (attempt + 1))   # 2s, 4s 退避
    raise last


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
    """三大法人買賣金額（市場合計），取外資買賣差額（換算億元）。
    證交所官網 BFI82U：回 {stat, fields, data} 格式，date 用今天。"""
    try:
        today = dt.datetime.now().strftime("%Y%m%d")
        d = _get_json(C.TWSE_BFI82U,
                      params={"response": "json", "date": today},
                      verify=False)
        if d.get("stat") != "OK" or not d.get("data"):
            print(f"  [!] 三大法人查無資料（stat={d.get('stat')}，可能非交易日或尚未公布）")
            return {"tw_foreign_net_twd": None}
        fields, data = d["fields"], d["data"]
        i_name = next((i for i, f in enumerate(fields) if "單位" in f), 0)
        i_diff = next((i for i, f in enumerate(fields) if "差額" in f), len(fields) - 1)
        # 外資買賣超 = 所有含「外資」的單位列（外資及陸資 + 外資自營商）買賣差額加總
        total, hit = 0.0, False
        for row in data:
            if "外資" in str(row[i_name]):
                v = _to_num(row[i_diff])
                if v is not None:
                    total += v
                    hit = True
        return {"tw_foreign_net_twd": round(total / 1e8, 2) if hit else None}
    except Exception as e:
        print(f"  [x] 三大法人失敗：{e}")
        return {"tw_foreign_net_twd": None}


def fetch_tw_margin():
    """市場融資餘額（散戶槓桿熱度）：官網 MI_MARGN selectType=MS 的『融資金額(仟元)』今日餘額，換算億元。"""
    try:
        today = dt.datetime.now().strftime("%Y%m%d")
        d = _get_json(C.TWSE_MARGIN_URL,
                      params={"response": "json", "date": today, "selectType": "MS"},
                      verify=False)
        if d.get("stat") != "OK":
            print(f"  [!] 融資融券查無資料（stat={d.get('stat')}，可能非交易日或尚未公布）")
            return {"tw_margin_balance_yi": None}
        rows = list(d.get("data") or [])
        if not rows and d.get("tables"):   # 新版 rwd 可能用 tables 包
            for tbl in d["tables"]:
                rows += tbl.get("data", [])
        margin_row = next((r for r in rows if r and "融資金額" in str(r[0])), None)
        if not margin_row:
            print(f"  [!] 融資融券找不到『融資金額』列，rows 樣本：{rows[:3]}")
            return {"tw_margin_balance_yi": None}
        bal_qian = _to_num(margin_row[-1])  # 今日餘額（仟元）
        # 仟元 → 億元（1 億 = 10^5 仟元）
        return {"tw_margin_balance_yi": round(bal_qian / 1e5, 1) if bal_qian else None}
    except Exception as e:
        print(f"  [x] 融資融券失敗：{e}")
        return {"tw_margin_balance_yi": None}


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
