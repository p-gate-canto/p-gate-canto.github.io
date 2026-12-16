#!/usr/bin/env python3
"""毎日の定期公開を、今この時に行うかを決める（GitHub Actions の publish.yml から呼ぶ）。

使い方:  python3 ops/publish_slot.py [--test] >> "$GITHUB_OUTPUT"
- 公開する時刻は、日付から決まる「その日の時」（日本時間 6〜21時台）と「分」。日ごとに変わり、同じ日なら何度計算しても同じ
- Actions は毎時動き、日本時間がその日の時に達していて、まだ今日の公開をしていなければ go=true を出す
  （Actions の遅れや失敗で時を過ぎても、その日のうちなら次の回で公開する）
- 決めた時ちょうどの回だけ、分の分だけ待ってから公開する（sleep の秒数を出す）
- --test は、公開せずにビルドと表示チェックだけを試すとき（go=true・mode=test・sleep=0）
出力: go=true|false / mode=publish|test / date=YYYY-MM-DD / sleep=秒 / slot=HH:MM
"""
import datetime
import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DAILY = ROOT / 'ops' / 'last-daily-run.txt'
JST = datetime.timezone(datetime.timedelta(hours=9))


def slot_for(date: str):
    h = int(hashlib.sha256(f'shiori-publish-{date}'.encode()).hexdigest(), 16)
    hour = 6 + h % 16            # 6〜21時
    minute = (h >> 8) % 50       # Actions は毎時7分ごろに動くので、待つ分を0〜49分にする
    return hour, minute


def main():
    now = datetime.datetime.now(JST)
    date = now.strftime('%Y-%m-%d')
    hour, minute = slot_for(date)
    out = {'date': date, 'slot': f'{hour:02d}:{minute + 7:02d}', 'mode': 'publish', 'sleep': '0', 'go': 'false'}
    if '--test' in sys.argv:
        out.update(go='true', mode='test')
    else:
        done = DAILY.exists() and DAILY.read_text(encoding='utf-8').strip() == date
        if not done and now.hour >= hour:
            out['go'] = 'true'
            if now.hour == hour:
                out['sleep'] = str(minute * 60)
    for k, v in out.items():
        print(f'{k}={v}')
    print(f'今日の公開予定 {out["slot"]}（日本時間）／ 判定：{out["go"]}', file=sys.stderr)


if __name__ == '__main__':
    main()
