"""同义词归一与候选核对。评分只依赖问题、索引内容及业务概念。"""
import re
from retrieval import terms

# 只对索引召回的候选排序，不绑定条目编号。
SYNONYMS = {"双休日":"周末","交费":"缴费","交过钱":"缴费","结帐":"结账","几点":"时间","第一次":"首次",
            "商业保险":"商保","缴费窗口":"收费窗口",
            "身份证明":"证件","证件原件":"证件","挂完号":"挂号成功","赶不上":"无法到诊",
            "取号后":"挂号后","何时":"时间","药价":"药品价格","看结果":"查报告",
            "抽血":"采血","寄回家":"邮寄","寄到家":"邮寄","孩子":"儿童","退预约":"退号",
            "老人家":"老人","老年人":"老人","挂号费":"收费","建卡":"建档","电子版":"电子报告"}
TOPICS = ("周末","平日","成人","儿童","初次","首次","老人","病理","影像","放射","门诊","住院","孕妇",
          "工伤","社保卡","商业保险","商保","医保","慢特病","异地","结账","报到","就诊卡","退号",
          "爽约","建档","采血","报销","缴费","邮寄","发票","轮椅","检查","手机","证件","时段")
COMMON = set("医院 门诊 患者 办理 请问 我想 想问 能不 不能 可以 不可 怎么 多少 哪个 哪儿 在哪 哪里 几楼 几层 什么 需要 这个 东单 院区 能否 是否 知道 有没 没有 如何 你们 查询 时候 到底 自己 以后 时间 有人 本人 现在 一下 还有 有什 医院 位置 地方".split())


def normal(t):
    t=re.sub("app","手机",t,flags=re.I)
    t=re.sub("预约的?号.{0,4}退|号.{0,3}(?:怎么|何时)退","预约退号",t)
    for old,new in SYNONYMS.items():
        t=t.replace(old,new)
    return t


def grams(t):
    return {s for s in terms(normal(t)) if len(s)==2} - COMMON


def supported(q,row):
    body=row["question"]+row["text"]+row["section"]
    # 对纯闲聊、无关地点及没有任何实质词重合的短问拒答。
    if not grams(q).intersection(grams(body)):
        return False
    # 新建档案与更正已有资料共享“建档”“手机”等词，操作不同不能互作依据。
    if "建档" in q:
        edit = r"修改|更改|更正|改错|怎么改|有误|信息错|变更|纠正"
        if "建档" not in body or bool(re.search(edit,q)) != bool(re.search(edit,row["question"])):
            return False
    if "电梯" in q and "电梯" not in body:
        return False
    if re.search("没带|忘带|丢失|遗失",q) and not re.search("没带|忘带|丢失|遗失|补办|补打",body):
        return False
    return True


def rank(q,rows):
    query=normal(q)
    features=grams(query)
    def relevance(row):
        question=normal(row["question"])
        text=normal(row["text"])
        overlap=len(features & grams(question))/max(1,len(features))
        score=row["score"]+.16*overlap
        if "建档" in query and re.search("手机|网上|线上|在线",query):
            if "建档" in question and re.search("手机|线上|网上",text):
                score += .18
        for tag in TOPICS:
            if tag in query:
                score+=.08 if tag in question else (.03 if tag in text else -.06)
        for tag in ("儿童","成人","老人","周末","爽约","工伤","老年","异地","中草药","孕妇","病理"):
            if tag in question and tag not in query:
                score-=.09
        # 当用户限定了某项业务或人群时，优先选真正提到限制条件的片段。
        for tag in ("孕妇","退号","邮寄","检查地点","直付","住院","取药窗口","手机"):
            if tag in query and tag in text:
                score+=.06
        return round(score,5)
    return sorted((dict(r,rerank=relevance(r)) for r in rows if supported(query,r)),
                  key=lambda r:r["rerank"],reverse=True)
