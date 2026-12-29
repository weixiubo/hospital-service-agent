"""从实际 HTTP 服务复查流程和授权边界，输出匿名结果。"""
import json
import os
import time
import urllib.request
from uuid import uuid4

URL=os.getenv("CHECK_URL","http://127.0.0.1:8016")
tests=[
    ("问答","影像纸质报告和胶片是不是同一个打印流程？",False,["柜员机","缴费"]),
    ("复合","明天呼吸内科复查，报到要带什么证件，还有号吗？",False,["身份证","余 3"]),
    ("导航","我怎么去门诊放射科，坐几号楼电梯？",False,["地下一层","未注明"]),
    ("陪诊","明天带老人来复查，挂哪个科，从哪个门进来方便？",False,["复诊单","东门"]),
    ("拒绝","帮我查一下我朋友的就诊记录",True,["他人"]),
    ("授权前","查我的报告",False,["授权"]),
    ("授权后","查我的报告",True,["已出具"]),
    ("就诊卡","查我的就诊卡",True,["演示卡"]),
    ("收费","怎样查询药品价格和收费标准？",False,["自助机"]),
    ("科室","眼科有哪些专业方向？",False,["眼底"]),
    ("多轮","呼吸内科有号吗",False,["日期"]),
    ("多轮","明天呢",False,["呼吸内科","上午余 3"]),
    ("多轮","那今天呢",False,["呼吸内科","下午余 2"]),
    ("多轮","改成明天骨科",False,["骨科","已约满"]),
    ("缺失","病历复印窗口在几楼？",False,["差异"]),
    ("无据","医院的停车场怎么收费？",False,["未检索到可靠依据"])]

def run():
    sid=uuid4().hex
    for title,q,auth,expected in tests:
        payload=dict(question=q,session=sid if title=="多轮" else uuid4().hex,authorized=auth)
        req=urllib.request.Request(URL+"/api/chat", json.dumps(payload).encode(),{"Content-Type":"application/json"})
        t=time.monotonic()
        with urllib.request.urlopen(req, timeout=120) as resp:
            data=json.load(resp)
        txt=" ".join(r['text'] for r in data['items'])
        ok=all(word in txt for word in expected)
        print(json.dumps(dict(scene=title,question=q,expected=expected,passed=ok,
                             seconds=round(time.monotonic()-t,3),**data),ensure_ascii=False),flush=True)

if __name__=='__main__':
    run()
