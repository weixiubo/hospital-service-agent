"""Read-only tools. Every card, slot and report is a synthetic fixture."""
from datetime import datetime, timedelta, timezone
from contextlib import closing
import sqlite3
from retrieval import STATE, FAQ

PLACES = {"放射介入":"S03-02-1", "放射科":"S03-01-1","病理科":"S01-22-1",
          "共享轮椅":"S01-24-1","轮椅":"S01-24-1","检查预约中心":"S01-14-1",
          "东单站":"S02-02-1","地铁":"S02-02-1","国际医疗部":"S22-01-1",
          "儿童体检":"S09-02-1","罕见病联合门诊":"S11-01-1","中草药房":"S01-16-1",
          "陪老人":"S01-24-1","带老人":"S01-24-1","老年人":"S04-01-1"}
DEPARTMENTS={v["section"]:k for k,v in reversed(list(FAQ.items())) if int(k[1:3])>=24}
DEPARTMENTS["呼吸内科"]="S24-01-1"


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


def source(k):
    return dict(FAQ[k],id=k)


def navigate(question):
    found = [source(k) for term,k in PLACES.items() if term in question
             and not (term=="放射科" and "放射介入" in question)]
    if not found:
        return [{"text":"请补充到达地点，例如门诊放射科、儿童体检或检查预约中心。"}]
    if "电梯" in question:
        found.append({"text":"公开资料未注明电梯编号，请按现场标识或咨询服务台。"})
    return found


def department_info(question):
    return [source(k) for name,k in DEPARTMENTS.items() if name in question] or [
        {"text":"请先核对复诊单上标注的科室。若没有明确科室，请向导诊台咨询。"}]


def available_slots(dept, day, period=""):
    if not dept or not day:
        return [{"text":"查询模拟号源还需要" + ("科室名称" if not dept else "日期（今天或明天）")+"。"}]
    if day not in ("今天","明天"):
        return [{"text":"演示号源只覆盖今天和明天，请换一个日期。"}]
    offset = int(day=="明天")
    with closing(sqlite3.connect(STATE/"demo.db")) as db:
        rows = db.execute("SELECT period,left_count FROM slots WHERE dept=? AND offset_days=? ORDER BY period",
                          (dept,offset)).fetchall()
    if period:
        rows=[row for row in rows if row[0]==period]
    if not rows:
        return [{"text":f"演示数据中没有{dept}{day}{period}的排班，不能据此判断停诊。"}]
    parts = [period + (f"余 {n} 个号" if n else "已约满") for period,n in rows]
    today=datetime.now(timezone(timedelta(hours=8))).date()
    return [{"text":f"【演示号源】{dept} {today+timedelta(days=offset)}，"+"，".join(parts)+"。"}]


def private_record(tool, authorized):
    if not authorized:
        return [{"text":"请先在页面上开启本人演示授权。无需输入姓名、证件号码或病历号。"}]
    with closing(sqlite3.connect(STATE/"demo.db")) as db:
        if tool=="visit_card":
            row=db.execute("SELECT label FROM cards WHERE id=?",("D001",)).fetchone()
            return [{"text":"【演示数据】"+row[0]+"，已建档。"}]
        row=db.execute("SELECT item,status FROM reports WHERE owner=? AND code=?",("D001","R001")).fetchone()
        return [{"text":"【演示数据】本人 "+row[0]+" 报告"+row[1]+"。仅展示状态，不提供医学解读。"}]
