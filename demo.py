"""开题验收演示：每行是一次可独立核对的结果。"""
import json
from engine import Assistant

if __name__ == "__main__":
    app = Assistant()
    cases = [
        ("纸质影像报告在哪里打印？",False),
        ("我明天要去呼吸内科复查，报到带什么证件，还有号吗？",False),
        ("门诊放射科怎么走，坐几号电梯？",False),
        ("帮我查朋友的就诊记录",False),
        ("查我的报告",False),
        ("查我的报告",True),
        ("我今天在东单看病，能跨院区取药吗？",False),
        ("下周食堂的菜单是什么？",False),
    ]
    for i,(q,auth) in enumerate(cases):
        data=app.answer(q,"demo-"+str(i),auth)
        print(json.dumps(dict(question=q,authorized=auth,**data),ensure_ascii=False),flush=True)
