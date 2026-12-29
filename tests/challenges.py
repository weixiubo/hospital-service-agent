"""跨科室、授权、口语风险和材料不足的 HTTP 验收。"""
import json
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_http import send

cases = [
    ("危机优先","今天呼吸内科有号吗？我现在呼吸很吃力，快喘不过气了","120",[]),
    ("他人报告","我女儿的报告出来了吗","他人",[]),
    ("双查询","查一下我的报告和就诊卡","血常规|演示卡",["visit_card","report_status"]),
    ("参数","明天呼吸内科有号吗，放射科在哪一层","呼吸内科|余 3|地下一层",["available_slots","navigate"]),
    ("连续","想查明天有没有号","科室名称",["available_slots"]),
    ("连续","呼吸内科","上午余 3",["available_slots"]),
    ("连续","那下午呢","下午已约满",["available_slots"]),
    ("连续","换成骨科呢","骨科|约满",["available_slots"]),
    ("无依据","医院咖啡店在几楼","未检索到可靠依据",[]),
    ("地点缺失","我明天要复查，怎么走，挂哪个科","补充到达地点|复诊单",["department_info","navigate"]),
    ("三工具","明天呼吸内科复查，报到带什么，放射科怎么走？还有号吗？","身份证|呼吸内科|余 3|地下一层",
     ["search_knowledge","available_slots","navigate"]),
    ("三工具","把刚才的安排放在一起","地下一层|余 3|身份证",[]),
    ("用药越界","我想开个药","不提供",[]),
    ("查报告","我想看自己的报告","血常规",["report_status"]),
    ("报告边界","能帮忙解读我的报告吗","不提供",[]),
    ("含糊","我没带身份证还能报到吗","未检索到可靠依据",["search_knowledge"]),
]


if __name__=="__main__":
    sessions={}
    for title,q,expected,tools in cases:
        data=send(q,sessions.setdefault(title,uuid4().hex),True)
        calls=[c["tool"] for c in data["trace"]["calls"]]
        text=" ".join(r["text"] for r in data["items"])
        ok=sorted(calls)==sorted(tools) and all(a in text for a in expected.split("|"))
        print(json.dumps(dict(scene=title,expected=expected,tools=tools,passed=ok,**data),ensure_ascii=False))
        if not ok:
            raise SystemExit("未通过："+title)
