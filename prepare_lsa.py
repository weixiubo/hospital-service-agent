"""将 FAQ 的 TF-IDF 矩阵压缩成 64 维潜在语义索引，在无模型时使用。"""
import json
from pathlib import Path
import numpy as np
from retrieval import FAQ, ROOT, matrix, digest

if __name__=='__main__':
    keys=list(FAQ)
    _, rows=matrix(keys)
    vocab=sorted(set().union(*rows))
    x=np.array([[r.get(t,0) for t in vocab] for r in rows])
    # 在较小的文档 Gram 矩阵上分解，投影新问题时只需它对文档的点积。
    values,u=np.linalg.eigh(x@x.T)
    idx=np.argsort(-values)[:64]
    s=np.sqrt(values[idx])
    basis=u[:,idx]
    data={'version':digest(),'projection':(basis/s).round(8).tolist(),
          'vectors':(basis*s).round(8).tolist()}
    (ROOT/'data/lsa.json').write_text(json.dumps(data,separators=(',',':')),encoding='utf8')
