#!/usr/bin/env python3
"""新しく書いた下書きを、キューに入れる前にまとめて点検する。

使い方:  python3 ops/draft_check.py slug1 slug2 ...
         python3 ops/draft_check.py --fix-paragraphs slug1 ...   # 150字を超える段落を、真ん中に近い文の切れ目で分けてから点検
点検すること（1つでも問題があれば終了コード1）:
- 段落（ops/paragraphs.py と同じ基準：150字以内）
- 同じ文末が4回以上続く所
- 禁止の定型句（CLAUDE.md と ops/drafting.md の一覧）
- 表と箇条書きの行が35%を超える／表が3つ以上
- タイトル35字以内・説明文60〜200字・説明文の締め（「〜を解説します」など）
- 主検索語（ops/seo_check.py の結果のうち、指定した記事の分）
- AIっぽさ（ops/ai_risk.py で「中」以上）
- 必要な節（実務メモ・参考資料、受験生向けは試験対策のポイント）と frontmatter（draft: true、exam、lawBaseDate）
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
POSTS = ROOT / 'src' / 'content' / 'posts'
BANNED = ['しましょう', 'が大切です', 'ことがあります', 'を整理します', 'ことができ', 'こともでき', '欠かせません',
          '可能性があります', 'という形です', '近道', '分かれ目', '落とし穴', 'のが妥当です', 'してください', 'で扱っています']
DESC_END = ('を解説します。', 'を取り上げます。', 'を整理します。')
EXAM_TAGS = ('税理士受験生向け', '社労士受験生向け', '診断士受験生向け')


def clean(s):
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s).replace('**', '')
    return re.sub(r'^(結論|ポイント|注意|補足)[：:]', '', s)


def split_long(slug):
    p = POSTS / f'{slug}.md'
    _, fm, body = p.read_text(encoding='utf-8').split('---', 2)
    out = []
    for para in re.split(r'(\n\s*\n)', body):
        s = para.strip()
        if not s or s[0] in '|#-!<>' or re.match(r'^\d+\.', s):
            out.append(para)
            continue
        if len(clean(s).replace('\n', '')) > 150:
            cuts = [m.end() for m in re.finditer('。', s)][:-1]
            if cuts:
                mid = min(cuts, key=lambda c: abs(c - len(s) / 2))
                para = para.replace(s, s[:mid] + '\n\n' + s[mid:])
        out.append(para)
    p.write_text('---' + fm + '---' + ''.join(out), encoding='utf-8')


def check(slug, seo_lines):
    issues = []
    p = POSTS / f'{slug}.md'
    if not p.exists():
        return [f'ファイルがない：{p}']
    text = p.read_text(encoding='utf-8')
    _, fm, body = text.split('---', 2)

    r = subprocess.run([sys.executable, str(ROOT / 'ops' / 'paragraphs.py'), slug], capture_output=True, text=True)
    if '問題なし' not in r.stdout:
        issues.append('段落：' + r.stdout.strip().replace('\n', ' ／ ')[:300])

    lines = [l for l in body.splitlines() if l.strip()]
    prose = [l for l in lines if not re.match(r'^(\||#|>|- |\d+\. |!\[|出典：)', l.strip())]
    sents = [s for s in re.split(r'(?<=。)', ''.join(prose)) if s.strip()]
    ends = [s.strip()[-3:] for s in sents]
    i = 0
    while i < len(ends):
        j = i
        while j + 1 < len(ends) and ends[j + 1] == ends[i]:
            j += 1
        if j - i + 1 >= 4:
            issues.append(f'文末「{ends[i]}」が{j - i + 1}回続く：' + ' / '.join(s.strip()[-20:] for s in sents[i:j + 1]))
        i = j + 1

    for w in BANNED:
        for ln in text.splitlines():
            if w in ln and not ln.lstrip().startswith('- ['):
                issues.append(f'禁止の定型句「{w}」：{ln.strip()[:60]}')

    struct = sum(1 for l in lines if re.match(r'^\s*(\||- |\d+\. )', l))
    if lines and struct / len(lines) > 0.35:
        issues.append(f'表と箇条書きが {struct / len(lines):.0%}（35%以下に）')
    if len(re.findall(r'\n\|\s*-{3}', body)) > 2:
        issues.append('表が3つ以上')

    title = re.search(r'^title:\s*(.*)$', fm, re.M).group(1).strip()
    desc = re.search(r'^description:\s*(.*)$', fm, re.M).group(1).strip()
    if len(title) > 35:
        issues.append(f'タイトルが{len(title)}字（35字以内）')
    if not 60 <= len(desc) <= 200:
        issues.append(f'説明文が{len(desc)}字（60〜200字）')
    if desc.endswith(DESC_END):
        issues.append('説明文の締めが定型（〜を解説します など）')
    if not re.search(r'^draft:\s*true\s*$', fm, re.M):
        issues.append('draft: true になっていない')

    heads = re.findall(r'^## (.+)$', body, re.M)
    for need in ('実務メモ', '参考資料'):
        if need not in heads:
            issues.append(f'「## {need}」がない')
    if '筆者記入欄' not in body and '【実務メモ】' not in body:
        issues.append('実務メモの記入欄がない')
    if not body.lstrip().startswith('> 結論：'):
        issues.append('本文が「> 結論：」で始まっていない')
    exam = any(t in fm for t in EXAM_TAGS)
    if exam:
        if '試験対策のポイント' not in heads:
            issues.append('受験生向けなのに「## 試験対策のポイント」がない')
        if not re.search(r'^exam:', fm, re.M):
            issues.append('受験生向けなのに exam がない')
        if '社労士受験生向け' in fm and ('基準日' not in body or not re.search(r'^lawBaseDate:', fm, re.M)):
            issues.append('社労士の記事に、令和9年度試験の基準日の一文か lawBaseDate がない')

    for ln in seo_lines:
        if ln.startswith(slug + '：'):
            issues.append('SEO：' + ln.split('：', 1)[1])

    r = subprocess.run([sys.executable, str(ROOT / 'ops' / 'ai_risk.py'), slug], capture_output=True, text=True)
    last = [l for l in r.stdout.splitlines() if slug in l]
    if last and last[-1].lstrip().startswith(('中', '高')):
        issues.append('AIっぽさ：' + last[-1].strip()[:120])
    return issues


def main():
    args = sys.argv[1:]
    fix = '--fix-paragraphs' in args
    slugs = [a for a in args if not a.startswith('--')]
    if not slugs:
        sys.exit(__doc__)
    if fix:
        for s in slugs:
            split_long(s)
    seo = subprocess.run([sys.executable, str(ROOT / 'ops' / 'seo_check.py')], capture_output=True, text=True).stdout.splitlines()
    bad = 0
    for s in slugs:
        iss = check(s, seo)
        if iss:
            bad += 1
            print(f'■ {s}')
            for x in iss:
                print('  - ' + x)
    print('問題なし' if not bad else f'要修正：{bad}本')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
