"""
進入點：抓取 → 存 Sheets → 推 Slack。
用法：
    python main.py             # 一律推播日報
    python main.py --alert-only  # 只有踩門檻才推（平常只進 Sheets）
"""

import argparse
import datetime as dt

import fetchers
import outputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--alert-only", action="store_true",
                        help="只有觸發警示才推 Slack")
    args = parser.parse_args()

    date_str = dt.datetime.now().strftime("%Y-%m-%d")
    print(f"=== 市場情緒追蹤 {date_str} ===")

    us, tw = fetchers.collect_all()

    prev_us, prev_tw = outputs.save_to_sheets(us, tw, date_str)

    text, has_alert = outputs.build_message(us, tw, date_str, prev_us, prev_tw)
    outputs.push_slack(text, only_on_alert=args.alert_only, has_alert=has_alert)

    print("=== 完成 ===")


if __name__ == "__main__":
    main()
