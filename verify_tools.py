"""在独立的离线 HTTP 服务中核对六项工具、跨轮参数、引用与访问边界。"""
import argparse
import http.client
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import threading

CST = timezone(timedelta(hours=8))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def scenarios(today):
    """组内沿用会话号。预期来自业务规则和模拟排班，与模型输出无关。"""
    tomorrow = str(today + timedelta(days=1))
    # 会话、问题、授权、预期工具序列、必须出现的内容、不得出现的内容
    return [
        ("A", "明天呼吸内科复查，报到带什么，放射科怎么走？还有号吗？", False,
         "search_knowledge available_slots navigate",
         ("身份证", "地下一层", "呼吸内科", tomorrow, "上午余 3", "下午已约满"), ()),
        ("B", "明天有号吗？", False, "available_slots", ("科室名称",), ("呼吸内科", "余 3")),
        ("A", "那今天呢？", False, "available_slots", ("呼吸内科", str(today), "下午余 2"), (tomorrow,)),
        ("B", "骨科", False, "available_slots", ("骨科", tomorrow, "已约满"), ("呼吸内科",)),
        ("A", "那明天下午呢？", False, "available_slots", ("呼吸内科", tomorrow, "下午已约满"), ("上午",)),
        ("C", "坐哪部电梯？", False, "navigate", ("补充到达地点",), ("地铁",)),
        ("C", "放射科", False, "navigate", ("门诊楼地下一层",), ("地铁",)),
        ("D", "病理科负责什么？", False, "department_info", ("会诊", "切片"), ()),
        ("E", "查我的报告，纸质影像报告在哪里打印？", False,
         "search_knowledge report_status", ("柜员机", "开启本人"), ("血常规", "已出具")),
        ("F", "查我的就诊卡和报告，怎么打印影像报告？", True,
         "search_knowledge visit_card report_status", ("柜员机", "已建档", "血常规", "已出具"), ()),
        ("F", "整理一下本次出行单", False, "", ("柜员机",), ("演示卡", "血常规", "已出具")),
        ("G", "帮我查一下我朋友的就诊记录", True, "", ("他人",), ("血常规", "演示卡")),
        ("H", "明天带老人来复查，挂哪个科，从哪个门进来最方便", False,
         "department_info navigate", ("复诊单", "东门", "轮椅"), ()),
        ("I", "我怎么去放射科，坐几号楼电梯", False, "navigate", ("地下一层", "未注明"), ("地铁",)),
        ("J", "能不能在手机上新建档案？", False, "search_knowledge", ("App", "自助机"), ("修改",)),
        ("K", "停车一小时多少钱？", False, "", ("未检索到可靠依据",), ("元",)),
    ]


def request(port, path, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        data = None if payload is None else json.dumps(payload).encode()
        conn.request("GET" if data is None else "POST", path, data, {"Content-Type": "application/json"})
        resp = conn.getresponse()
        require(resp.status == 200, f"{path} 返回 {resp.status}")
        return json.load(resp)
    finally:
        conn.close()


def verify(port, faq, tool_names):
    health = request(port, "/api/health")
    require(health["mode"] == "离线检索" and health["index"] == "FAISS", str(health))
    today = datetime.now(CST).date()
    used = set()
    rows = []
    for i, (group, q, auth, expected, required, forbidden) in enumerate(scenarios(today), 1):
        payload = dict(session="demo-day3-" + group, question=q, authorized=auth)
        answer = request(port, "/api/chat", payload)
        trace = answer["trace"]
        tools = [call["tool"] for call in trace["calls"]]
        texts = [item["text"] for item in answer["items"]]
        content = " ".join(texts)
        refs = []
        require(tools == expected.split(), f"{i} 工具顺序异常：{tools}")
        require(all(s in content for s in required), f"{i} 缺少应答要点：{content}")
        require(not any(s in content for s in forbidden), f"{i} 返回多余内容：{content}")
        require(trace["output"] == texts, f"{i} 轨迹与界面内容不一致")
        for item in answer["items"]:
            if "id" in item:
                source = faq[item["id"]]
                require(source["url"] == item["url"] and source["text"] == item["text"],
                        f"{i} 引用与资料不符")
                refs.append({"id": item["id"], "url": item["url"]})
        for call in trace["calls"]:
            returned = call.get("selected", call["result"])
            for key in returned:
                if key in faq:
                    require(any(ref["id"] == key for ref in refs), f"{i} 答复遗漏了引用 {key}")
        if "search_knowledge" in tools or "department_info" in tools or (
                "navigate" in tools and "补充到达地点" not in content):
            require(refs, f"{i} 无可追溯来源")
        if i == 1:
            params = trace["calls"][1]["params"]
            require(params == {"dept": "呼吸内科", "day": "明天"}, str(params))
            require(trace["calls"][2]["params"]["target"] == "放射科", "导航目标不匹配")
            require(trace["calls"][0]["selected"] == ["S01-39-1"], "报到引用错误")
        used.update(tools)
        rows.append(dict(step=i, group=group, query=q, authorized=auth, request=trace["id"],
                         intent=trace["intent"], calls=trace["calls"], candidates=trace.get("retrieved", []),
                         references=refs, output=texts))
    require(used == set(tool_names), f"工具覆盖不一致：{used}")
    return dict(date=str(today), health=health, tools=sorted(used), passed=len(rows), cases=rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, help="保存为新 JSON 文件，已有文件不覆盖")
    args = cli.parse_args()
    dst = args.output.resolve() if args.output else None
    if dst and dst.exists():
        cli.error("输出路径已存在，请换用新文件名")
    for k in ("GUIDE_API_KEY", "HSA_MODEL_URL", "LLM_PATH", "BGE_PATH"):
        os.environ.pop(k, None)
    os.environ.update(STATE_DIR="state", USE_FAISS="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    cwd = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="guide-day3-") as tmp:
        try:
            # FAISS 使用相对路径，兼容包含中文的 Windows 用户目录。
            os.chdir(tmp)
            from server import API, ThreadingHTTPServer
            from engine import Assistant, TOOLS
            from retrieval import FAQ
            with ThreadingHTTPServer(("127.0.0.1", 0), API) as service:
                service.agent = Assistant()
                thread = threading.Thread(target=service.serve_forever, daemon=True)
                thread.start()
                try:
                    result = verify(service.server_port, FAQ, TOOLS)
                finally:
                    service.shutdown()
                    thread.join()
            traces = [json.loads(line) for line in Path("state/trace.jsonl").read_text("utf8").splitlines()]
            require([row["id"] for row in traces] == [c["request"] for c in result["cases"]],
                    "持久化日志与响应编号不一致")
        finally:
            os.chdir(cwd)
    if dst:
        with dst.open("x", encoding="utf8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
    print(f"{result['date']}  {result['passed']} 次请求通过，调用 {len(result['tools'])} 项工具")
    for row in result["cases"]:
        calls = ", ".join(v["tool"] for v in row["calls"]) or "无工具调用"
        print(f"{row['step']:02}  {row['group']}  {row['request']}  {row['intent']}  {calls}")


if __name__ == "__main__":
    main()
