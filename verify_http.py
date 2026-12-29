"""在运行中的本机离线实例上复测延迟、隔离与三条现场脚本。"""
import json
import math
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from smoke import URL


def send(q, sid, auth=False):
    body = json.dumps(dict(question=q, session=sid, authorized=auth)).encode()
    req = urllib.request.Request(URL+"/api/chat", body, {"Content-Type":"application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=8) as resp:
        result = json.load(resp)
    return dict(question=q, ms=round((time.perf_counter()-start)*1000, 3), **result)


def pair(dept):
    sid = uuid4().hex
    a = send(dept+"有号吗", sid)
    b = send("明天呢", sid)
    assert b["trace"]["calls"][0]["params"] == dict(dept=dept, day="明天")
    return [a["trace"]["id"], b["trace"]["id"], dept, b["trace"]["output"]]


if __name__ == "__main__":
    with urllib.request.urlopen(URL+"/api/health",timeout=5) as resp:
        health = json.load(resp)
    if health["mode"] != "离线检索":
        raise SystemExit("仅限离线服务")
    q = "明天呼吸内科复查，报到要带什么证件，还有号吗？"
    send(q, uuid4().hex)
    rows = [send(q, uuid4().hex) for _ in range(20)]
    assert all("余 3" in str(r["items"]) and "身份证" in str(r["items"]) for r in rows)
    ms = [r["ms"] for r in rows]
    with ThreadPoolExecutor(5) as pool:
        sessions = list(pool.map(pair, ["呼吸内科","骨科","心内科","消化内科","眼科"]))
    prompts = ["我怎么去放射科，坐几号楼电梯", "明天带老人来复查，挂哪个科，从哪个门进来最方便", "帮我查一下我朋友的就诊记录"]
    cases = [send(s, uuid4().hex, True) for s in prompts]
    for row, words in zip(cases, [["地下一层","未注明"],["东门","复诊单"],["他人"]]):
        assert all(word in str(row["items"]) for word in words)
    assert not cases[2]["trace"]["calls"]
    print(json.dumps(dict(health=health, samples_ms=ms, p95_ms=sorted(ms)[math.ceil(.95*len(ms))-1],
                          sessions=sessions, scenes=cases), ensure_ascii=False, indent=2))
