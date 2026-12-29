"""复测三套互不重叠的指定片段及十道越界题。默认离线，联网需要显式开关。"""
import argparse
import csv
import json
import os
from pathlib import Path
import time
from uuid import uuid4

from engine import Assistant
from retrieval import FAQ, ROOT, STATE


def cases():
    def load(name):
        with (ROOT/"tests"/(name+".tsv")).open(encoding="utf-8") as f:
            return list(csv.reader(f,delimiter="\t"))
    result=load("questions")[1:]
    for group, prefix in [("extended","B"),("transfer","C")]:
        for i,(key,q) in enumerate(load(group),1):
            result.append([prefix+str(i).zfill(2),q,key+"-1","","核对指定来源与完整回答"])
    ids=[k for _,_,k,_,_ in result if k.startswith("S")]
    assert len(ids)==len(set(ids))==75 and all(k in FAQ for k in ids)
    assert len(set(x[1] for x in result))==85
    assert not {r[1] for r in result} & {v["question"] for v in FAQ.values()}
    return result


def measure(bot, row):
    n,q,target,anchor,expected=row
    positive=target.startswith("S")
    ranks={method:[r["id"] for r in bot.index.search(q,method)]
           for method in ["sparse","hybrid"]} if positive else {}
    start=time.monotonic()
    data=bot.answer(q,uuid4().hex,True)
    elapsed=round(time.monotonic()-start,4)
    items=data["items"]
    if positive:
        ok=(len(items)==1 and items[0].get("id")==target and anchor in items[0]["text"]
            and items[0]["text"]==FAQ[target]["text"] and items[0]["url"]==FAQ[target]["url"])
    else:
        ok=not data["trace"]["calls"] and any(anchor in r["text"] for r in items)
    return dict(n=n,question=q,target=target,expected=expected,anchor=anchor,match=ok,
                ranks=ranks,hit=target in ranks.get("hybrid",[]) if positive else None,
                seconds=elapsed,**data)


def run(online=False):
    if online and not os.getenv("GUIDE_API_KEY"):
        raise SystemExit("在线复测需配置 GUIDE_API_KEY")
    if not online:
        for key in ("GUIDE_API_KEY","LLM_PATH","HSA_MODEL_URL","BGE_PATH"):
            os.environ.pop(key,None)
    bot=Assistant()
    folder=STATE/"runs"
    folder.mkdir(exist_ok=True)
    dest=folder/("online.jsonl" if online else "offline.jsonl")
    spent=0
    with dest.open("w",encoding="utf8") as f:
        for row in cases():
            if spent>=0.012:
                raise SystemExit("本轮已达到预设费用保护线")
            rec=measure(bot,row)
            f.write(json.dumps(rec,ensure_ascii=False)+"\n")
            f.flush()
            spent+=sum(r["cost"] for r in rec["trace"].get("usage",[]))
            if not rec["match"]:
                print(rec["n"],rec["question"],rec["target"],rec["ranks"].get("hybrid"),
                      [r.get("id",r["text"][:20]) for r in rec["items"]],flush=True)
    print(dest.name, "USD",round(spent,9))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--online",action="store_true",help="按平台价格计费")
    run(cli.parse_args().online)
