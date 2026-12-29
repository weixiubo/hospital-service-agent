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


class Index:
    def __init__(self):
        self.keys = list(DOCS)
        texts = [" ".join([t, w, w, a]) for t, _, _, w, a in DOCS.values()]
        counts = [terms(x) for x in texts]
        df = Counter(t for row in counts for t in row)
        self.idf = {k: 1 + log((len(texts)+1)/(v+1)) for k, v in df.items()}
        self.sparse = [self.vector(c) for c in counts]
        self.collection = None
        if os.getenv("BGE_PATH"):
            self.build_dense(texts)

    def vector(self, counts):
        v = {k: n*self.idf[k] for k, n in counts.items() if k in self.idf}
        norm = sqrt(sum(x*x for x in v.values())) or 1
        return {k: val/norm for k, val in v.items()}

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
                                   metadatas=[{"version":stamps[k],"url":HOST+DOCS[k][2]} for k in keys])
        stale = set(seen) - set(self.keys)
        if stale:
            self.collection.delete(ids=list(stale))

    def search(self, question):
        query = self.vector(terms(question))
        scores = {k: sum(v*doc.get(t,0) for t,v in query.items()) for k,doc in zip(self.keys,self.sparse)}
        if self.collection is not None:
            v = self.encoder.encode(["为这个句子生成表示以用于检索相关文章："+question],
                                    normalize_embeddings=True, show_progress_bar=False)
            res = self.collection.query(query_embeddings=v.tolist(), n_results=len(DOCS),include=["distances"])
            for k,d in zip(res["ids"][0],res["distances"][0]):
                scores[k] = .55*scores[k] + .45*max(0,min(1,(1-d-.6)/.4))
        result = []
        for k,score in sorted(scores.items(), key=lambda kv: -kv[1])[:3]:
            title, section, path, keywords, text = DOCS[k]
            if score >= .18 and any(w in question for w in keywords.split()):
                result.append(dict(id=k,title=title,section=section,url=HOST+path,text=text,score=round(score,4)))
        return result
