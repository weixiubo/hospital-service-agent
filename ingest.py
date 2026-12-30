"""离线构建。源文件的每一条均含主题、问题、答复，保留定位信息。"""
import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "data"


def parse(path):
    if path.suffix == ".docx":
        from docx import Document
        return [p.text for p in Document(path).paragraphs if p.style.name=="Normal"]
    if path.suffix == ".pdf":
        from pypdf import PdfReader
        rows=[]
        for page_no,page in enumerate(PdfReader(path).pages,1):
            lines = [line.strip() for line in page.extract_text().splitlines() if line.strip()]
            if not lines:
                raise ValueError(f"{path.name} 第 {page_no} 页无文字层，请核对原文")
            if "｜" not in lines[0]:
                lines = lines[1:]  # 整理稿每页可带一行标题
            for line in lines:
                if line.count("｜") >= 2 or ("｜" in line and (not rows or rows[-1].endswith("。"))):
                    rows.append(line)
                elif not rows:
                    raise ValueError(f"{path.name} 第 {page_no} 页缺少问答起始行")
                else:
                    rows[-1]+=line
        return rows
    return [s.removeprefix("- ") for s in path.read_text(encoding="utf-8-sig").splitlines()
            if s.strip() and not s.startswith("#")]


def split(text, limit=240, overlap=40):
    if not 0<=overlap<limit:
        raise ValueError("重叠长度不合法")
    while len(text)>limit:
        at=text.rfind("。",limit//2,limit)
        cut=at+1 if at>overlap else limit
        yield text[:cut]
        text=text[cut-overlap:]
    yield text


def build():
    records={}
    seen=set()
    with (ROOT/'sources.csv').open(encoding='utf-8-sig') as f:
        sources=list(csv.DictReader(f))
    for key in ("id", "url", "file"):
        values = {s[key].strip() for s in sources}
        if "" in values or len(values) != len(sources):
            raise ValueError(f"来源清单中 {key} 为空或重复，请核对后再建库")
    for s in sources:
        path=ROOT/'documents'/s['file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=s['sha256']:
            raise ValueError('资料版本变化，先复核来源并更新登记表：'+s['file'])
        lines=parse(path)
        if not any(line.strip() for line in lines):
            raise ValueError(f"{path.name} 未识别到问答内容")
        for n,line in enumerate(lines,1):
            if not line.strip():
                continue
            fields = line.replace('\u200b','').split('｜', 2)
            if len(fields) != 3:
                raise ValueError(f"{path.name} 第 {n} 条应为 章节｜问题｜回答")
            section,q,a=[' '.join(x.split()) for x in fields]
            if not q or not a or a in seen:
                continue
            seen.add(a)
            for j,part in enumerate(split(a),1):
                key=f"{s['id']}-{n:02d}-{j}"
                records[key]=dict(title=s['title'],section=section,question=q,text=part,url=s['url'],source=s['file'])
    count=sum(len(re.findall('[一-龥]',a)) for a in seen)
    print(f"{len(sources)} 个来源，{len(seen)} 个去重问答，{len(records)} 块，回答正文 {count} 个汉字")
    if len(sources)<30 or len(seen)<100 or count<10000:
        raise ValueError("来源、问答或正文未达到最低数量，保留原索引")
    (ROOT/'faq.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    build()
