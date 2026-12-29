"""Read-only tools. Every card, slot and report is a synthetic fixture."""
from datetime import date, timedelta
from contextlib import closing
import sqlite3
from retrieval import STATE, DOCS, HOST

PLACES = {"放射科":"G02","病案科":"G12","病理科":"G13","轮椅":"G09","预约中心":"G03","东单站":"G01"}
DEPTS = {"放射科":("门诊放射科与放射介入门诊的位置不同，请按检查单上的项目确认。","G02"),
         "病理科":("办理外院病理切片会诊时，先核对原报告和相应切片。","G13")}


def init():
    with closing(sqlite3.connect(STATE/"demo.db")) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS cards(id TEXT PRIMARY KEY, label TEXT);
        CREATE TABLE IF NOT EXISTS reports(owner TEXT, code TEXT PRIMARY KEY, item TEXT, status TEXT);
        CREATE TABLE IF NOT EXISTS slots(dept TEXT, offset_days INT, period TEXT, left_count INT,
                                         PRIMARY KEY(dept,offset_days,period));
        INSERT OR IGNORE INTO cards VALUES('D001','演示卡 · 01');
        INSERT OR IGNORE INTO reports VALUES('D001','R001','血常规','已出具'),('D002','R002','影像报告','审核中');
        INSERT OR IGNORE INTO slots VALUES('呼吸内科',1,'上午',3),('呼吸内科',1,'下午',0),
        ('呼吸内科',0,'下午',2),('心内科',1,'上午',2),('消化内科',1,'上午',1),('骨科',1,'上午',0);
        """)


def source(k, text=None):
    title,section,path,_,body = DOCS[k]
    return dict(id=k,title=title,section=section,url=HOST+path,text=text or body)


def navigate(question):
    found = [source(k) for term,k in PLACES.items() if term in question]
    if not found:
        return [{"text":"请补充到达地点，例如门诊放射科、病案科或检查预约中心。"}]
    if "电梯" in question:
        found.append({"text":"公开资料未注明电梯编号，请按现场标识或咨询服务台。"})
    return found


def department_info(question):
    return [source(k,desc) for name,(desc,k) in DEPTS.items() if name in question] or [
        {"text":"暂未收录该科室介绍，请核对科室名称。"}]


def available_slots(dept, day):
    if not dept or not day:
        return [{"text":"查询模拟号源还需要" + ("科室名称" if not dept else "日期（今天或明天）")+"。"}]
    if day not in ("今天","明天"):
        return [{"text":"演示号源只覆盖今天和明天，请换一个日期。"}]
    offset = int(day=="明天")
    with closing(sqlite3.connect(STATE/"demo.db")) as db:
        rows = db.execute("SELECT period,left_count FROM slots WHERE dept=? AND offset_days=? ORDER BY period",
                          (dept,offset)).fetchall()
    if not rows:
        return [{"text":f"演示数据中没有{dept}{day}的排班，不能据此判断停诊。"}]
    parts = [period + (f"余 {n} 个号" if n else "已约满") for period,n in rows]
    return [{"text":f"【演示号源】{dept} {date.today()+timedelta(days=offset)}，"+"，".join(parts)+"。"}]


def private_record(tool, authorized):
    if not authorized:
        return [{"text":"请先在页面上开启本人演示授权。无需输入姓名、证件号码或病历号。"}]
    with closing(sqlite3.connect(STATE/"demo.db")) as db:
        if tool=="visit_card":
            row=db.execute("SELECT label FROM cards WHERE id=?",("D001",)).fetchone()
            return [{"text":"【演示数据】"+row[0]+"，已建档。"}]
        row=db.execute("SELECT item,status FROM reports WHERE owner=? AND code=?",("D001","R001")).fetchone()
        return [{"text":"【演示数据】本人 "+row[0]+" 报告"+row[1]+"。仅展示状态，不提供医学解读。"}]
