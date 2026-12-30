"""Public guide search with an offline lexical path and an optional dense index."""
from collections import Counter
from math import log, sqrt
from pathlib import Path
import json
import os
import re

ROOT = Path(__file__).resolve().parent
STATE = Path(os.getenv("STATE_DIR", ROOT / "state"))
STATE.mkdir(exist_ok=True)
HOST = "https://www.pumch.cn"
DOCS = {row[0]: row[1:] for row in json.loads((ROOT/"data/guide.json").read_text("utf-8"))}


def terms(s):
    runs = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]+", s.lower())
    return Counter(word[i:i+n] for word in runs for n in (1, 2) for i in range(len(word)-n+1))


FAQ = json.loads((ROOT/"data/faq.json").read_text(encoding="utf-8"))


def digest():
    import hashlib
    return hashlib.sha256((ROOT/"data/faq.json").read_bytes()).hexdigest()


def vector(counts, idf):
    v={k:n*idf[k] for k,n in counts.items() if k in idf}
    norm=sqrt(sum(x*x for x in v.values())) or 1
    return {k:x/norm for k,x in v.items()}


def matrix(keys):
    counts=[terms(FAQ[k]["question"]*3+" "+FAQ[k]["section"]+" "+FAQ[k]["text"]) for k in keys]
    df=Counter(t for row in counts for t in row)
    idf={k:1+log((len(keys)+1)/(n+1)) for k,n in df.items()}
    return idf,[vector(c,idf) for c in counts]


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


class Index:
    def __init__(self):
        self.keys=list(FAQ)
        self.idf,self.sparse=matrix(self.keys)
        self.collection=None
        self.lsa=None
        self.faiss_index=None
        if os.getenv("BGE_PATH"):
            self.build_dense([r["question"]+" "+r["text"] for r in FAQ.values()])
        elif (ROOT/"data/lsa.json").exists():
            data=json.loads((ROOT/"data/lsa.json").read_text())
            if data["version"]==digest():
                self.lsa=data
                if os.getenv("USE_FAISS")=="1":
                    self.build_faiss()

    def build_faiss(self):
        import faiss
        import numpy as np
        vec=np.asarray(self.lsa["vectors"], dtype="float32")
        stamp=STATE/"faiss.version"
        path=STATE/"faq.faiss"
        import hashlib
        version=hashlib.sha256((ROOT/"data/lsa.json").read_bytes()).hexdigest()
        if path.is_file() and stamp.is_file() and stamp.read_text()==version:
            self.faiss_index=faiss.read_index(str(path))
        else:
            faiss.normalize_L2(vec)
            self.faiss_index=faiss.IndexFlatIP(vec.shape[1])
            self.faiss_index.add(vec)
            faiss.write_index(self.faiss_index,str(path))
            stamp.write_text(version)

    def lsa_scores(self, u):
        if self.faiss_index is None:
            return [dot(u,v)/max(sqrt(dot(u,u)*dot(v,v)),1e-8) for v in self.lsa["vectors"]]
        import faiss
        import numpy as np
        query=np.asarray([u], dtype="float32")
        faiss.normalize_L2(query)
        distances,ids=self.faiss_index.search(query,len(self.keys))
        result=[0.0]*len(self.keys)
        for i,score in zip(ids[0],distances[0]):
            result[i]=float(score)
        return result

    def build_dense(self, texts):
        import hashlib
        os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
        import chromadb
        from sentence_transformers import SentenceTransformer
        self.encoder = SentenceTransformer(os.environ["BGE_PATH"], device="cpu", local_files_only=True)
        db = chromadb.PersistentClient(path=str(STATE/"chroma"))
        self.collection = db.get_or_create_collection("dongdan_guide", embedding_function=None,
                                                       metadata={"hnsw:space": "cosine"})
        old = self.collection.get(include=["metadatas"])
        seen = {k: m["version"] for k, m in zip(old["ids"], old["metadatas"])}
        stamps = {k: hashlib.sha256(t.encode()).hexdigest() for k, t in zip(self.keys,texts)}
        changed = [i for i,k in enumerate(self.keys) if seen.get(k) != stamps[k]]
        if changed:
            keys = [self.keys[i] for i in changed]
            batch = [texts[i] for i in changed]
            vecs = self.encoder.encode(batch, normalize_embeddings=True, show_progress_bar=False)
            self.collection.upsert(ids=keys, documents=batch, embeddings=vecs.tolist(),
                                   metadatas=[{"version":stamps[k],"url":FAQ[k]["url"]} for k in keys])
        stale = set(seen) - set(self.keys)
        if stale:
            self.collection.delete(ids=list(stale))

    def search(self,question,mode="hybrid"):
        # 在生成查询向量前归一常用说法，避免“建卡”只召回卡片或挂号类文档。
        if "建卡" in question or "建档" in question:
            question = re.sub("app", "手机", question.replace("建卡", "建档"), flags=re.I)
            question = re.sub("在?手机上", "手机", question)
        q=vector(terms(question),self.idf)
        lexical=[sum(w*d.get(t,0) for t,w in q.items()) for d in self.sparse]
        scores=lexical
        if mode!="sparse" and self.collection is not None:
            v=self.encoder.encode(["为这个句子生成表示以用于检索相关文章："+question],
                                  normalize_embeddings=True,show_progress_bar=False)
            res=self.collection.query(query_embeddings=v.tolist(), n_results=len(FAQ),include=["distances"])
            sims={k:1-d for k,d in zip(res["ids"][0],res["distances"][0])}
            dense=[max(0,min(1,(sims[k]-.60)/.40)) for k in self.keys]
            scores=[.50*a+.50*b for a,b in zip(lexical,dense)] if mode=="hybrid" else dense
        elif mode!="sparse" and self.lsa:
            u=[dot(col,lexical) for col in zip(*self.lsa["projection"])]
            dense=self.lsa_scores(u)
            scores=[.70*a+.30*b for a,b in zip(lexical,dense)]
        out=[]
        for i in sorted(range(len(scores)),key=scores.__getitem__,reverse=True)[:3]:
            key=self.keys[i]
            if scores[i]>=.18:
                out.append(dict(FAQ[key],id=key,score=round(scores[i],4)))
        return out
