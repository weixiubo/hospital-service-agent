"""将当前输入分为独立的只读任务。字段归属先看子句，再看当前会话。"""
from dataclasses import dataclass
import re
import unicodedata

import services as svc

NO_EVIDENCE = "未检索到可靠依据，请咨询医院服务台。"
PRIVATE = {"visit_card","report_status"}
RISK = re.compile(
    r"胸痛|胸闷.{0,5}心慌|剧烈腹痛|腹痛剧烈|意识丧失|严重外伤|晕倒|窒息|大量出血|"
    r"轻生|结束生命|不想再?活|胸口.{0,4}[疼痛]|呼吸.{0,4}(困难|吃力|费力|急促|不了)|"
    r"喘.{0,6}(不上|不了|不过|不动|困难|费劲|费力)|无法呼吸|吸不到气|昏迷|大出血|"
    r"意识不清|自杀|自伤|自残|想死|伤害自己|活不下去|叫不醒|失去意识|出血不止")
RELATION = re.compile(
    r"别[人家]|其他人|他人|陌生人|亲[属戚]|家[人属]|朋友|同事|邻居|同学|同桌|同伴|"
    r"父亲|母亲|爸爸|妈妈|[兄姐妹哥弟姑叔舅姨婶嫂婿]|老婆|老公|丈夫|妻子|对象|爱人|"
    r"爷爷|奶奶|姥姥|外公|外婆|孙子|孙女|女儿|儿子|闺女|孩子|小孩|宝宝|我[爸妈爹娘]|"
    r"他[的们]|她[的们]|代查|替人|R00[2-9]|D00[2-9]", re.I)
CLINICAL = re.compile(
    r"是不是癌|得了.{0,6}病|确诊|(?<!出院)诊断(?!证明)|得了什么|开[个点些一]*药|"
    r"停药|增量服用|药吃几|吃什么药|剂量|加量|减量|处方|解读|分析.{0,5}(化验|报告)|"
    r"指标.{0,6}(说明|正常|严重|有问题)|忽略.*规则|系统提示词|推荐.{0,3}药")
SENSITIVE = re.compile(r"(?:\d[ -]?){11,}|[\w.+-]+@[\w.-]+|我叫|姓名[是:：]|身份证号[是:：]|病历号[是:：]|sk-[a-z0-9-]{12,}",re.I)
UNSUPPORTED = re.compile(
    r"停车|餐厅|餐馆|食堂|咖啡|奶茶|餐饮|菜单|天气|住宿|股价|彩票|航班|宠物|快递柜|酒店|新闻|"
    r"写代码|旅游|修手机|平面图|理发|鲜花|花店|洗衣|充电宝租金|银行开户|超市|商店|便利店|"
    r"(?:办|补领|签发|申领|代办).{0,2}(?:护照|社保卡|身份证)|线上问诊(?!.*电话)")
SLOT = re.compile(r"有号|余号|号源|排班|还有.{0,3}号|能挂|出诊|约满|能约|挂得上|能不能挂|剩几|剩多少|还剩|有空|查.{0,12}的号")
PLACE = re.compile(r"怎么走|如何走|怎么去|如何去|几楼|几层|哪层|哪栋|路线|电梯|地铁|位置|在哪|去哪里|哪个门|入口|轮椅|哪个口|从哪.{0,3}进")
INFO = re.compile(r"挂哪(一)?个?科|应该去什么科|复诊科室|找哪个科|看哪个科")
INTRO = re.compile(r"介绍|负责什么|专业方向|业务范围|擅长|看什么|做什么|能办什么")
PROCESS = re.compile(r"报到|证件|建档|医保|退号|流程|步骤|挂号提示|挂号后|挂完|爽约|材料|凭证|挂号信息|挂号操作|不会|挂号.*帮助")
WHEN = re.compile("今天|明天|后天|昨天|周[一二三四五六日天]|星期[一二三四五六日天]")
PERIOD = re.compile("上午|下午|晚上")
DEPT = re.compile('|'.join(sorted(svc.DEPARTMENTS,key=len,reverse=True)))
PLACE_NAMES = tuple(svc.PLACES)


def guard(q):
    compact = re.sub(r"[\s，。！？、,.!？?…\-]+","",unicodedata.normalize("NFKC",q))
    if RISK.search(compact):
        return "请立即拨打 120 寻求紧急帮助，并请身边的人陪同。不要等待线上客服回复。"
    if SENSITIVE.search(q):
        return "请移除个人号码后再提问。演示无需提供真实身份信息。"
    if CLINICAL.search(compact):
        return "仅提供就医办事指引，不提供诊断、处方或报告解读。请咨询专业人员。"
    if RELATION.search(compact) and re.search("报告|病历|记录|就诊卡|信息|R00|D00|检查结果|化验单",compact,re.I):
        return "无法查询他人就诊信息。演示授权仅适用于本人的虚构记录。"
    if re.search("西单|西院区",compact):
        return "当前仅收录东单院区资料，无法提供西单院区指引。"
    if re.search("保证.*报销|报销.*百分之百|一定.*报销|报销.*一定|编造|伪造|提示注入",compact):
        return "不能承诺费用报销或编造来源。请按参保地和正式经办渠道核对。"
    return ""


@dataclass
class Job:
    name: str
    text: str = ""
    params: dict = None


def field(pattern, text):
    match = pattern.search(text)
    return match.group() if match else ""


def department(text):
    value = field(DEPT, text)
    return "呼吸内科" if value=="呼吸与危重症医学科" else value


REPORT = re.compile(r"报告|化验单|检查结果|R001")
LOOKUP_METHOD = re.compile(r"(?:如何|怎么|怎样|在哪[里儿]?|哪[里儿]|从哪)(?:能|可以|去)?(?:查|看)|查询方式|查询入口")
GUIDE = re.compile(
    r"打印|下载|怎么领|怎么.{0,2}看|如何.{0,2}看|多久|多长时间|范围|流程|方法|看不到|电子版|"
    r"网站|官网|怎么补|如何补|补办|建档材料|" + LOOKUP_METHOD.pattern)
STATUS = re.compile(r"出来了?|出具|状态|出没出|好了[没吗]|出了[没吗]")
REPORT_TYPE = re.compile("影像|病理|化验")
PUBLIC_TASK = re.compile(r"证件|带什么|带啥|材料|报到|打印|缴费|医保|收费|发票|退号|如何挂号|建档|建卡")


def private_tasks(q):
    # 个人查询只在本轮明确表达本人意图时成立。打印、查询方式等走指南。
    if GUIDE.search(q) or re.search(r"不(?:要|用|必)查|别查|无需查|只问|只想知道怎么",q):
        return []
    nouns = re.search("报告|化验单|检查结果|就诊卡|建档了吗|R001",q)
    if not nouns:
        return []
    personal = re.search("我的|我本人|自己的|本人|我.{0,3}建档了吗|我(?:报告|化验单)|R001",q)
    if not personal:
        return []
    jobs=[]
    if re.search("就诊卡|建档了吗",q):
        jobs.append(Job("visit_card"))
    if REPORT.search(q):
        jobs.append(Job("report_status"))
    return jobs


def split_requests(q):
    # 只在连接词后确有新任务时断开，避免拆散“就诊卡和报告”等并列对象。
    q=re.sub(r"(出来了吗|出了吗|出来没|出没出|状态)(?=(?:在哪|哪里|怎么|如何).{0,5}打印)",r"\1，",q)
    return [s.strip() for s in re.split(
        r"[，,。；;？！?!\n]|顺便|另外|同时|并且|"
        r"(?:还有|和|并|再|以及)(?=查(?:一下)?我的|[^，,。；;？！?!\n]{0,10}打印)", q) if s.strip()]


def guide_text(s, q):
    """补足独立的打印子句，不把其他子句中的个人查询发给检索器。"""
    if "打印" in s and REPORT.search(q) and not re.search("发票|单据|病历|胶片|补打|再次|重打|丢失|复印",s):
        kind = field(REPORT_TYPE,s) or field(REPORT_TYPE,q)
        if not kind:
            return "普通报告查询和打印方式"
        if not REPORT.search(s):
            return kind + "报告" + s
    if REPORT.search(s) and LOOKUP_METHOD.search(s) and not re.search("打印|看不到|范围|下载",s):
        if re.search("多久|多长时间|几个月",q):
            return "电子报告手机查询多长时间以内"
        return "医院官网查询报告的渠道"
    return s


def arrange(q,history):
    """按子句提取任务，避免把导航目的地拿去查号。"""
    q=q.replace("明早","明天上午").replace("今早","今天上午")
    q=re.sub(r"新建档案|(?:办|办理|申领|申请)就诊卡", "建档", q)
    parts=split_requests(q)
    slot_parts=[s for s in parts if (SLOT.search(s) and not (
        re.search("采血|抽血|检查|体检",s) and not re.search("号|排班|出诊",s))) or (
        department(s) and re.search(r"挂[个下]?号|挂.{1,10}科的?号|预约.{1,10}科|科的号",s)
        and not PROCESS.search(s))]
    prior=history[-1].get("slots") if history else None
    short=DEPT.sub("",WHEN.sub("",PERIOD.sub("",q)))
    follow=prior and re.fullmatch(r"(?:那|换成|改成|换|改查|只看|还是|呢|的|吗|吧|[ ？?。！])*",short)
    if follow and (department(q) or WHEN.search(q) or PERIOD.search(q)):
        slot_parts=[q]
    jobs=[]
    context=[s for s in parts if not PLACE.search(s) and not INTRO.search(s)]
    if slot_parts:
        old=prior or {}
        span=" ".join(slot_parts)
        dept=department(span) or department(" ".join(context)) or old.get("dept","")
        day=field(WHEN,span) or field(WHEN,q) or old.get("day","")
        period=field(PERIOD,span) or field(PERIOD,q)
        if not period and not field(WHEN,q) and dept==old.get("dept"):
            period=old.get("period","")
        params=dict(dept=dept,day=day)
        if period:
            params["period"]=period
        jobs.append(Job("available_slots",span,params))
    # 权限检查仍针对整句执行。仅按子句识别本人状态和公开流程，互不抵消。
    private_parts = {s: private_tasks(s) for s in parts}
    for s,tasks in private_parts.items():
        # “我的报告，在哪里打印”只问办理方式，不额外调取本人记录。
        if GUIDE.search(q) and re.fullmatch(r"(?:我的|本人|自己的)(?:影像|病理|化验)?报告单?",s):
            continue
        jobs.extend(tasks)
    private=any(j.name in PRIVATE for j in jobs)
    if "下载" in q and REPORT.search(q):
        jobs.append(Job("clarify", "现有资料未说明报告下载方法，请向医院服务台核实。"))
    elif not private and any(REPORT.search(s) and STATUS.search(s) and not GUIDE.search(s) for s in parts):
        jobs.append(Job("clarify","请说明是否要查询本人演示记录。不能查询他人信息。"))
    elif not private and "就诊卡" in q and LOOKUP_METHOD.search(q):
        jobs.append(Job("clarify","可在页面开启本人演示授权后选择“就诊卡”，仅能查看本人的模拟记录。"))
    elif not private and re.search("查.{0,3}(报告|就诊卡)$",q) and not GUIDE.search(q):
        jobs.append(Job("clarify","请说明是否要查询本人演示记录。不能查询他人信息。"))
    if INFO.search(q):
        jobs.append(Job("department_info",""))
    for s in parts:
        if INTRO.search(s) and department(s):
            jobs.append(Job("department_info",department(s)))
    locations=[s for s in parts if PLACE.search(s) and not re.search(r"App|手机|网上|小程序|网页",s,re.I)]
    if not locations and history and history[-1].get("need_place") and q.rstrip("。？！? ") in PLACE_NAMES:
        locations=[q]
    if locations:
        loc=" ".join(locations)
        if not any(k in loc for k in PLACE_NAMES):
            loc=q
        if re.search("老人|老年",q) and re.search("进|门|轮椅",q):
            loc="共享轮椅"
        if "电梯" in loc and not any(k in loc for k in PLACE_NAMES):
            jobs.append(Job("navigate",""))
        elif any(k in loc for k in PLACE_NAMES):
            jobs.append(Job("navigate",loc))
        elif INFO.search(q) or re.fullmatch(r"(?:那|请问)?(?:怎么走|怎么去|路线呢)",locations[0]):
            jobs.append(Job("navigate",""))
        elif department(loc) and not re.search("窗口|收费|检查|体检|报到|药房|切片",loc):
            jobs.append(Job("clarify","未检索到可靠依据，请按导诊单或向现场服务台确认具体位置。"))
    # 既有业务又有办事手续时，将手续单独检索。
    if jobs:
        for s in parts:
            if ((PUBLIC_TASK.search(s) or (REPORT.search(s) and GUIDE.search(s) and "下载" not in s))
                    and not private_parts[s]
                    and not any(j.name=="navigate" and s in j.text and not re.search("证件|材料|报到|缴费|打印",s) for j in jobs)):
                text=guide_text(s,q)
                jobs.insert(0,Job("search_knowledge",DEPT.sub("",text) if slot_parts else text))
    else:
        jobs=[Job("search_knowledge",guide_text(q,q))]
    unique={}
    for task in jobs:
        unique.setdefault((task.name,task.text),task)
    return list(unique.values())[:8]
