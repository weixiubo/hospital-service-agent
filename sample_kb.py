"""离线重建项目知识库并随机抽查。用法见 --help，默认不修改原始数据。"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def create_index(folder):
    """从四种资料重新解析，生成投影，在隔离目录中写入并重新载入 FAISS。"""
    shutil.copytree(DATA / "documents", folder / "data" / "documents")
    for rel in ["data/guide.json", "data/sources.csv", "ingest.py", "retrieval.py", "prepare_lsa.py"]:
        shutil.copy2(ROOT / rel, folder / rel)
    env = dict(os.environ, STATE_DIR="state", USE_FAISS="1", PYTHONUTF8="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    env.pop("BGE_PATH", None)
    for task in [["ingest.py"], ["prepare_lsa.py"],
                 ["-c", "from retrieval import Index; print('FAISS vectors:', Index().faiss_index.ntotal)"]]:
        subprocess.run([sys.executable, "-B", *task], cwd=folder, env=env, check=True)
    return env


def cases():
    with (ROOT / "tests/questions.tsv").open(encoding="utf8") as f:
        next(f)
        rows = [(n, q, target) for n, q, target, *_ in csv.reader(f, delimiter="\t")
                if target.startswith("S")]
    for filename, prefix in [("extended", "B"), ("transfer", "C")]:
        with (ROOT / f"tests/{filename}.tsv").open(encoding="utf8") as f:
            for i, (key, q) in enumerate(csv.reader(f, delimiter="\t"), 1):
                rows.append((f"{prefix}{i:02}", q, key + "-1"))
    return rows


def inspect_index(args, folder, env):
    # FAISS 在部分 Windows 环境不支持含中文的绝对路径，使用工作目录相对路径。
    old = Path.cwd()
    os.chdir(folder)
    try:
        os.environ.pop("BGE_PATH", None)
        os.environ.update({k: env[k] for k in ["STATE_DIR","USE_FAISS","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS"]})
        sys.path.insert(0, str(folder))
        from retrieval import Index, FAQ
        from evidence_rules import rank
        db = Index()
        assert db.faiss_index.ntotal == len(FAQ)
        pool = cases()
        assert len(pool) == len(set(row[1] for row in pool)) == 75
        assert all(row[2] in FAQ for row in pool)
        selected = random.Random(args.seed).sample(pool, args.count)
        results = []
        for n, q, gold in selected:
            rows = db.search(q)
            ranked = rank(q, rows)
            ids = [r["id"] for r in rows]
            hit = ids.index(gold) + 1 if gold in ids else None
            chosen = ranked[0]["id"] if ranked else None
            print(f"\n{n}  {q}  目标 {gold}  初排 {hit}  重排首项 {chosen}")
            for item in rows:
                print(f'  {item["id"]}  {item["score"]:.4f}  {item["text"]}')
            results.append(dict(n=n, question=q, expected=gold, position=hit, selected=chosen,
                                candidates=rows, reordered=[(r["id"],r["rerank"]) for r in ranked]))
        meta = dict(seed=args.seed, pool=len(pool), count=len(selected), dimension=db.faiss_index.d,
                    vectors=db.faiss_index.ntotal, backend="FAISS IndexFlatIP",
                    sources_sha256=hashlib.sha256((DATA/"sources.csv").read_bytes()).hexdigest(),
                    hits=sum(x["position"] is not None for x in results),
                    first=sum(x["position"]==1 for x in results),
                    after=sum(x["selected"]==x["expected"] for x in results), cases=results)
        print(f'\n前3命中 {meta["hits"]}/{args.count}，首位 {meta["first"]}，重排首位 {meta["after"]}')
        if args.query:
            for x in db.search(args.query):
                print(x["id"], x["score"], x["text"], x["url"])
        return meta
    finally:
        os.chdir(old)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--count", type=int, default=10, help="抽样量，1 至 75")
    cli.add_argument("--seed", type=int, default=20261230, help="固定种子可复测同一批问题")
    cli.add_argument("--query", help="另查一句话，不纳入样本统计")
    cli.add_argument("--output", type=Path, help="另存为新的 JSON 文件，已有文件不覆盖")
    args = cli.parse_args()
    if not 1 <= args.count <= 75:
        cli.error("抽样量必须在 1 至 75 之间")
    if args.output and args.output.exists():
        cli.error("输出文件已存在，请指定新文件名")
    with tempfile.TemporaryDirectory(prefix="kb-sample-") as temp:
        folder = Path(temp)
        meta = inspect_index(args, folder, create_index(folder))
    if args.output:
        with args.output.open("x",encoding="utf8") as f:
            json.dump(meta,f,ensure_ascii=False,indent=2)


if __name__=="__main__":
    main()
