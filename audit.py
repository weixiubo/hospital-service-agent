"""从已保存的原始记录复算指标，全程不调用模型。"""
from pathlib import Path
import json
import csv

ROOT=Path(__file__).resolve().parent


def load(name):
    return json.loads((ROOT/"evidence"/("v2-"+name+".json")).read_text("utf8"))


def rows(name):
    f=ROOT/"evidence"/("v2-"+name+".jsonl")
    return [json.loads(line) for line in f.read_text("utf8").splitlines()]


def labels():
    def read(t):
        with (ROOT/"tests"/(t+".tsv")).open(encoding="utf8") as f:
            return list(csv.reader(f,delimiter="\t"))
    cases=[(q,k) for n,q,k,anchor,expected in read("questions")[1:]]
    for group in ["extended","transfer"]:
        cases.extend((q,k+"-1") for k,q in read(group))
    return cases


def check(record, faq):
    key=record["target"]
    answers=record["items"]
    if not key.startswith("S"):
        return not record["trace"]["calls"] and record["anchor"] in answers[0]["text"]
    for answer in answers:
        if answer.get("id"):
            ref=faq[answer["id"]]
            assert (ref["text"],ref["url"])==(answer["text"],answer["url"])
    return len(answers)==1 and answers[0].get("id")==key and record["anchor"] in answers[0]["text"]


def report(backend):
    data=rows(backend)
    expected=labels()
    assert [(r["question"],r["target"]) for r in data[:85]]==expected
    faq=json.loads((ROOT/"data/faq.json").read_text("utf8"))
    print(backend)
    for r in data[:85]:
        assert r["match"]==check(r,faq)
        excerpt=r["trace"].get("extract")
        if excerpt:
            assert excerpt["text"] in faq[excerpt["id"]]["text"]
    for tag,part in [("原题",data[:30]),("扩展",data[40:70]),("补充",data[70:85])]:
        lexical=sum(r["target"] in r["ranks"]["sparse"] for r in part)
        hits=sum(r["target"] in r["ranks"]["hybrid"] for r in part)
        misses=[r["n"] for r in part if not check(r,faq)]
        print(f"  {tag} {len(part)} 题，字符前三 {lexical}，混合前三 {hits}，指定引用 {len(part)-len(misses)}，差异 {misses}")
    print("  干扰题通过",sum(check(r,faq) for r in data[30:40]),"/ 10")
    if backend=="online":
        assert len(data)==101
        steps=data[85:]
        total=sum(all(w in " ".join(it["text"] for it in r["items"]) for w in r["expected"]) for r in steps)
        print("  在线配置流程",total,"/ 16")
        print("  原题第 05 题实际引用",data[4]["items"][0].get("id"),"；预标",data[4]["target"])


if __name__=="__main__":
    report("offline")
    report("online")
    for name in ("run1","run2","run3","challenges"):
        events=rows(name)
        assert len(events)==16
        print(name,sum(x["passed"] for x in events),"/ 16")
    remote=load("remote")
    assert remote["end_ms"]-remote["start_ms"]==remote["elapsed_ms"]
    print("本机空镜像 / 异机镜像源 / 异机默认源，毫秒",load("cold")["elapsed_ms"],
          remote["elapsed_ms"],remote["default_index_run"]["elapsed_ms"])
    print("异机通过数",sum(x["match"] for x in remote["check"]),"/ 85")
    print("指定引用是严格的编号检查，内容可用性需结合实际答复复核。")
