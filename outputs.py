"""
輸出：寫進 Google Sheets（留歷史）+ 推 Slack。
順勢版：寫入前先讀 Sheet 上一筆，算日變化，警示聚焦「轉折/動能」。
"""

import os
import requests

import config as C

try:
    import pygsheets
except ImportError:
    pygsheets = None


def _num(x):
    """Sheet 讀回來都是字串，轉 float；失敗回 None。"""
    if x is None or x == "":
        return None
    try:
        return float(str(x).replace(",", ""))
    except ValueError:
        return None


# ────────────────────────────────────────────────────────────
# Google Sheets
# ────────────────────────────────────────────────────────────
def _open_sheet():
    if pygsheets is None:
        print("  [x] 未安裝 pygsheets，略過寫入 Sheets")
        return None
    sa_file = os.environ.get("GSHEET_SA_FILE", "service_account.json")
    if not os.path.exists(sa_file):
        print(f"  [x] 找不到 service account 檔（{sa_file}），略過 Sheets")
        return None
    gc = pygsheets.authorize(service_account_file=sa_file)
    return gc.open(C.GSHEET_NAME)


def _read_last_record(sheet, tab_name):
    """讀該分頁最後一筆（昨天的資料），給日變化用。沒有就回 None。"""
    try:
        wks = sheet.worksheet_by_title(tab_name)
        records = wks.get_all_records()   # 以第 1 列為表頭
        return records[-1] if records else None
    except Exception:
        return None


def _append_row(sheet, tab_name, row_dict):
    try:
        wks = sheet.worksheet_by_title(tab_name)
    except Exception:
        wks = sheet.add_worksheet(tab_name)
    headers = wks.get_row(1, include_tailing_empty=False)
    if not headers:
        headers = list(row_dict.keys())
        wks.update_row(1, headers)
    row = [row_dict.get(h, "") for h in headers]
    wks.append_table(values=[row], start="A1", overwrite=False)


def save_to_sheets(us, tw, date_str):
    """先讀上一筆再寫入，回傳 (prev_us, prev_tw) 給警示算日變化。"""
    sheet = _open_sheet()
    if sheet is None:
        return None, None
    prev_us = _read_last_record(sheet, C.GSHEET_TAB_US)
    prev_tw = _read_last_record(sheet, C.GSHEET_TAB_TW)
    _append_row(sheet, C.GSHEET_TAB_US, {"date": date_str, **_flatten(us)})
    _append_row(sheet, C.GSHEET_TAB_TW, {"date": date_str, **_flatten(tw)})
    print("  [ok] 已寫入 Google Sheets")
    return prev_us, prev_tw


def _flatten(d):
    return {k: v for k, v in d.items()
            if not k.startswith("_") and not isinstance(v, (dict, list))}


# ────────────────────────────────────────────────────────────
# 警示判斷（順勢框架，靠日變化抓轉折）
# ────────────────────────────────────────────────────────────
def evaluate_alerts(us, tw, prev_us=None, prev_tw=None):
    alerts = []
    t = C.THRESHOLDS
    prev_us = prev_us or {}
    prev_tw = prev_tw or {}

    # ── 美股情緒動能 ──
    fg = _num(us.get("cnn_fg_score"))
    fg_p = _num(prev_us.get("cnn_fg_score"))
    if fg is not None:
        if fg >= t["cnn_fg_extreme_greed"]:
            alerts.append(f"🟩 美股 F&G {fg:.0f} 極度貪婪 → 多頭動能強，順勢做多環境（留意過熱）")
        elif fg <= t["cnn_fg_extreme_fear"]:
            alerts.append(f"🟥 美股 F&G {fg:.0f} 極度恐慌 → 空方動能強，弱勢延續，別接刀")
        if fg_p is not None and abs(fg - fg_p) >= t["cnn_fg_daily_move"]:
            arrow = "↑" if fg > fg_p else "↓"
            alerts.append(f"⚡ F&G 單日{arrow}{abs(fg-fg_p):.0f}（{fg_p:.0f}→{fg:.0f}）情緒動能轉向")

    # ── VIX 急拉（變盤/趨勢加速）──
    vix = _num(us.get("vix"))
    vix_p = _num(prev_us.get("vix"))
    if vix is not None and vix_p:
        chg = (vix - vix_p) / vix_p * 100
        if chg >= t["vix_spike_pct"]:
            alerts.append(f"🟥 VIX 單日 +{chg:.0f}%（{vix_p:.1f}→{vix:.1f}）波動率急拉，慎防變盤")
        if vix >= t["vix_high"]:
            alerts.append(f"🟥 VIX {vix:.1f} 偏高（>{t['vix_high']}），高波動環境")

    # ── 外資台指期方向翻轉（順勢最核心）──
    foi = _num(tw.get("tw_foreign_fut_net_oi"))
    foi_p = _num(prev_tw.get("tw_foreign_fut_net_oi"))
    if foi is not None and foi_p is not None:
        if foi_p <= 0 < foi:
            alerts.append(f"🟢 外資台指期翻多（{foi_p:.0f}→{foi:.0f} 口）→ 順勢偏多訊號")
        elif foi_p >= 0 > foi:
            alerts.append(f"🔴 外資台指期翻空（{foi_p:.0f}→{foi:.0f} 口）→ 順勢偏空訊號")

    return alerts


def _arrow(cur, prev):
    """日變化箭頭，附在數值後面當動能提示。"""
    c, p = _num(cur), _num(prev)
    if c is None or p is None:
        return ""
    d = c - p
    if d == 0:
        return " →"
    return f" {'↑' if d > 0 else '↓'}{abs(d):g}"


def build_message(us, tw, date_str, prev_us=None, prev_tw=None):
    prev_us = prev_us or {}
    prev_tw = prev_tw or {}
    alerts = evaluate_alerts(us, tw, prev_us, prev_tw)
    lines = [f"📊 *市場情緒日報* `{date_str}`"]

    fg = us.get("cnn_fg_score")
    fg_r = us.get("cnn_fg_rating")
    vix = us.get("vix")
    lines.append(
        f"🇺🇸 F&G `{fg}`{_arrow(fg, prev_us.get('cnn_fg_score'))} ({fg_r})"
        f" ｜ VIX `{vix}`{_arrow(vix, prev_us.get('vix'))}"
    )

    pc = tw.get("tw_pc_oi_ratio")
    foi = tw.get("tw_foreign_fut_net_oi")
    fnet = tw.get("tw_foreign_net_twd")
    lines.append(f"🇹🇼 P/C 未平倉 `{pc}%`{_arrow(pc, prev_tw.get('tw_pc_oi_ratio'))}")
    if foi is not None or fnet is not None:
        side = "淨多" if (_num(foi) or 0) > 0 else "淨空"
        lines.append(
            f"　外資台指期 `{foi}` 口（{side}）{_arrow(foi, prev_tw.get('tw_foreign_fut_net_oi'))}"
            f" ｜ 現貨買賣超 `{fnet}` 億"
        )

    if alerts:
        lines.append("")
        lines.append("⚠️ *觸發訊號*")
        lines.extend(alerts)

    return "\n".join(lines), bool(alerts)


def push_slack(text, only_on_alert=False, has_alert=False):
    webhook = os.environ.get("SLACK_WEBHOOK_URL")
    if not webhook:
        print("  [x] 未設定 SLACK_WEBHOOK_URL，略過推播")
        print("──── 訊息預覽 ────\n" + text)
        return
    if only_on_alert and not has_alert:
        print("  [i] 無訊號，依設定不推播（僅進 Sheets）")
        return
    resp = requests.post(webhook, json={"text": text}, timeout=C.TIMEOUT)
    print(f"  [{'ok' if resp.ok else 'x'}] Slack 推播 status={resp.status_code}")
