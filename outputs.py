"""
輸出：寫進 Google Sheets（留歷史）+ 推 Slack（只在踩門檻時標紅）。
"""

import datetime as dt
import os
import requests

import config as C

try:
    import pygsheets
except ImportError:
    pygsheets = None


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


def _append_row(sheet, tab_name, row_dict):
    try:
        wks = sheet.worksheet_by_title(tab_name)
    except Exception:
        wks = sheet.add_worksheet(tab_name)
    headers = wks.get_row(1, include_tailing_empty=False)
    if not headers:
        headers = list(row_dict.keys())
        wks.update_row(1, headers)
    # 依現有表頭順序排，缺的補空，避免欄位錯位
    row = [row_dict.get(h, "") for h in headers]
    wks.append_table(values=[row], start="A1", overwrite=False)


def save_to_sheets(us, tw, date_str):
    sheet = _open_sheet()
    if sheet is None:
        return
    _append_row(sheet, C.GSHEET_TAB_US, {"date": date_str, **_flatten(us)})
    _append_row(sheet, C.GSHEET_TAB_TW, {"date": date_str, **_flatten(tw)})
    print("  [ok] 已寫入 Google Sheets")


def _flatten(d):
    """把巢狀 raw 物件丟掉、只留純量，方便存表。"""
    return {k: v for k, v in d.items()
            if not k.startswith("_") and not isinstance(v, (dict, list))}


# ────────────────────────────────────────────────────────────
# 門檻判斷 → 警示文字
# ────────────────────────────────────────────────────────────
def evaluate_alerts(us, tw):
    alerts = []
    t = C.THRESHOLDS

    fg = us.get("cnn_fg_score")
    if fg is not None:
        if fg <= t["cnn_fg_extreme_fear"]:
            alerts.append(f"🟥 美股 F&G {fg} → 極度恐慌")
        elif fg >= t["cnn_fg_extreme_greed"]:
            alerts.append(f"🟩 美股 F&G {fg} → 極度貪婪")

    vix = us.get("vix")
    if vix is not None and vix > t["vix_high"]:
        alerts.append(f"🟥 VIX {vix} > {t['vix_high']}")

    pc = tw.get("tw_pc_oi_ratio")
    if pc is not None:
        if pc > t["tw_pc_oi_high"]:
            alerts.append(f"🟥 台指 P/C 未平倉比 {pc}% 偏高（避險濃）")
        elif pc < t["tw_pc_oi_low"]:
            alerts.append(f"🟧 台指 P/C 未平倉比 {pc}% 偏低（偏樂觀/過熱）")

    return alerts


def build_message(us, tw, date_str):
    alerts = evaluate_alerts(us, tw)
    lines = [f"📊 *市場情緒日報* `{date_str}`"]

    # 美股摘要
    fg = us.get("cnn_fg_score")
    fg_r = us.get("cnn_fg_rating")
    vix = us.get("vix")
    lines.append(f"🇺🇸 F&G `{fg}` ({fg_r}) ｜ VIX `{vix}`")

    # 台股摘要
    pc = tw.get("tw_pc_oi_ratio")
    pcv = tw.get("tw_pc_vol_ratio")
    lines.append(f"🇹🇼 P/C 未平倉 `{pc}%` ｜ 成交量 `{pcv}%`")

    foi = tw.get("tw_foreign_fut_net_oi")
    fnet = tw.get("tw_foreign_net_twd")
    if foi is not None or fnet is not None:
        side = "淨多" if (foi or 0) > 0 else "淨空"
        lines.append(f"　外資台指期未平倉 `{foi}` 口（{side}）｜現貨買賣超 `{fnet}` 億")

    if alerts:
        lines.append("")
        lines.append("⚠️ *觸發警示*")
        lines.extend(alerts)

    return "\n".join(lines), bool(alerts)


def push_slack(text, only_on_alert=False, has_alert=False):
    webhook = os.environ.get("SLACK_WEBHOOK_URL")
    if not webhook:
        print("  [x] 未設定 SLACK_WEBHOOK_URL，略過推播")
        print("──── 訊息預覽 ────\n" + text)
        return
    if only_on_alert and not has_alert:
        print("  [i] 無警示，依設定不推播（僅進 Sheets）")
        return
    resp = requests.post(webhook, json={"text": text}, timeout=C.TIMEOUT)
    print(f"  [{'ok' if resp.ok else 'x'}] Slack 推播 status={resp.status_code}")
