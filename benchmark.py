"""端到端测试。排名独立于最终回答；记录自动初筛结果，供逐条复核。"""
import csv
import json
import os
from pathlib import Path
from engine import Assistant
from retrieval import ROOT, FAQ

def run():
    app=Assistant()
    mode='online' if os.getenv('GUIDE_API_KEY') else ('qwen' if app.llm else 'offline')
    folder=ROOT/'state'/'runs'
    folder.mkdir(parents=True,exist_ok=True)
    with open(ROOT/'tests/questions.tsv',encoding='utf8') as src:
        cases=list(csv.reader(src,delimiter='\t'))[1:]
    assert len(set(c[1] for c in cases))==40
    assert not set(c[1] for c in cases) & {f['question'] for f in FAQ.values()}
    with open(folder/(mode+'-eval.jsonl'),'w',encoding='utf8') as f:
        for n,q,key,anchor,expect in cases:
            pos = key.startswith("S")
            ranks={}
            if pos:
                assert anchor in FAQ[key]["text"],(n,anchor)
                for method in (['sparse','dense','hybrid'] if app.index.collection else ['sparse','hybrid']):
                    rows=app.index.search(q,method)
                    ranks[method]=[v["id"] for v in rows]
            data=app.answer(q,"isolate"+n,True)
            hit=key in ranks.get('hybrid',[]) if pos else None
            matches=any(r.get("id")==key and anchor in r["text"] for r in data["items"]) if pos else (
                any(anchor in r["text"] for r in data["items"]) and not data['trace']['calls'])
            result=dict(n=n,question=q,target=key,anchor=anchor,expected=expect,ranks=ranks,hit=hit,
                        match=matches,**data)
            print(n,hit,matches,','.join(r.get('id','-') for r in data['items']),flush=True)
            f.write(json.dumps(result,ensure_ascii=False)+'\n')
            f.flush()

if __name__=='__main__':
    run()
