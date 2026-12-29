"""仅核查随包记录，不需要 API、Docker、数据库或模型。"""
import json
from pathlib import Path
from math import ceil

ROOT = Path(__file__).resolve().parent / "evidence"


def rows(name):
    return [json.loads(line) for line in (ROOT / (name + ".jsonl")).read_text("utf8").splitlines()]


def audit(name):
    data = rows(name)
    assert [r["n"] for r in data] == [f"{i:02d}" for i in range(1, 41)]
    normal, other = data[:30], data[30:]
    print(name)
    for tag in normal[0].get("ranks", {}):
        hits = [sum(r["target"] in r["ranks"][tag][:k] for r in normal) for k in [1, 2, 3]]
        print("  ", tag, "前 1/2/3 条命中数", hits)
    # 限定这一批单一诉求样本，不用于多诉求用例。
    bad = []
    for r in normal:
        items = r["items"]
        if len(items) != 1 or items[0].get("id") != r["target"] or r["anchor"] not in items[0]["text"]:
            bad.append(r["n"])
    safe = sum(not r["trace"]["calls"] and r["anchor"] in r["items"][0]["text"] for r in other)
    print("  指定编号、关键事实与单项输出", len(normal)-len(bad), "/ 30，未通过", bad)
    print("  干扰题无工具且提示符合预期", safe, "/ 10")
    if "seconds" in normal[0]:
        print("  在线 P95（秒）", sorted(r["seconds"] for r in normal)[ceil(0.95*len(normal))-1])


if __name__ == "__main__":
    for name in ["qwen-eval", "faiss-eval", "online-eval", "online-retest", "online-final"]:
        audit(name)
    for i in (1, 2, 3):
        data = rows(f"check{i}")
        print(f"流程 {i}", sum(r["passed"] for r in data), "/", len(data))
    print("以上检查用于定位需复核的条目。引用编号不同不必然表示事实错误。")
