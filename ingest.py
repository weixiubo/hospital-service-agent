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
        for page in PdfReader(path).pages:
            lines = page.extract_text().splitlines()[1:]
            for line in lines:
                if "｜" in line and (not rows or rows[-1].endswith("。")):
                    rows.append(line)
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
    assert len({s['url'] for s in sources})==len(sources)
    for s in sources:
        path=ROOT/'documents'/s['file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=s['sha256']:
            raise ValueError('资料版本变化，先复核来源并更新登记表：'+s['file'])
        for n,line in enumerate(parse(path),1):
            section,q,a=[' '.join(x.split()) for x in line.replace('\u200b','').split('｜')]
            if not q or not a or a in seen:
                continue
            seen.add(a)
            for j,part in enumerate(split(a),1):
                key=f"{s['id']}-{n:02d}-{j}"
                records[key]=dict(title=s['title'],section=section,question=q,text=part,url=s['url'],source=s['file'])
    count=sum(len(re.findall('[一-龥]',a)) for a in seen)
    print(f"{len(sources)} 个来源，{len(seen)} 个去重问答，{len(records)} 块，回答正文 {count} 个汉字")
    assert len(sources)>=30 and len(seen)>=100 and count>=10000
    (ROOT/'faq.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    build()
