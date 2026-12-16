#!/usr/bin/env python3
"""同じ文末が4回以上続く所を表示する。使い方: python3 ops/runs.py slug1 slug2 ..."""
import re,sys
for slug in sys.argv[1:]:
    body=open(f'src/content/posts/{slug}.md').read().split('---',2)[2]
    lines=[l for l in body.splitlines() if l.strip()]
    prose=[l for l in lines if not re.match(r'^(\||#|>|- |\d+\. |!\[|出典：)', l.strip())]
    sents=[s for s in re.split(r'(?<=。)',''.join(prose)) if s.strip()]
    ends=[s.strip()[-3:] for s in sents]
    i=0
    while i<len(ends):
        j=i
        while j+1<len(ends) and ends[j+1]==ends[i]: j+=1
        if j-i+1>=4: print(slug, j-i+1, ends[i], '|', ' / '.join(s.strip()[-25:] for s in sents[i:j+1]))
        i=j+1
