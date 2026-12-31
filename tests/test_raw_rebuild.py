"""在没有历史样例、旧索引或 FAQ 缓存的目录中验证交付数据。"""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RawRebuild(unittest.TestCase):
    @unittest.skipUnless(
        all(find_spec(name) for name in ("docx", "pypdf", "numpy", "faiss")),
        "完整建库测试需安装 requirements-build.txt 和 requirements-cpu.txt",
    )
    def test_from_manifest_and_documents_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            # 只复制登记表和原始资料，不带入任何预生成的检索文件。
            shutil.copytree(ROOT / "data/documents", work / "data/documents")
            shutil.copy2(ROOT / "data/sources.csv", work / "data/sources.csv")
            for script in ("ingest", "prepare_lsa", "retrieval", "sample_kb", "evidence_rules"):
                shutil.copy2(ROOT / f"{script}.py", work)
            (work / "tests").mkdir()
            for dataset in ("questions", "extended", "transfer"):
                shutil.copy2(ROOT / f"tests/{dataset}.tsv", work / "tests")

            with (work / "data/sources.csv").open(encoding="utf-8-sig", newline="") as f:
                sources = {row["file"]: row["url"] for row in csv.DictReader(f)}
            for command in (["ingest.py"], ["prepare_lsa.py"],
                            ["sample_kb.py", "--count", "10", "--seed", "20261231",
                             "--output", "sample.json"]):
                subprocess.run([sys.executable, "-B", "-X", "utf8", *command],
                               cwd=work, check=True, timeout=90, stdout=subprocess.PIPE)
            docs = json.loads((work / "data/faq.json").read_text("utf8"))
            self.assertEqual({row["source"] for row in docs.values()}, set(sources))
            self.assertGreaterEqual(len(docs), 100)
            sample = json.loads((work / "sample.json").read_text("utf8"))
            self.assertEqual(sample["vectors"], len(docs))
            self.assertEqual(len(sample["cases"]), 10)
            self.assertGreaterEqual(sample["hits"], 9)
            for entry in sample["cases"]:
                self.assertIn(entry["expected"], docs)
                for row in entry["candidates"]:
                    self.assertEqual(row["url"], sources[row["source"]])
                    self.assertEqual(row["text"], docs[row["id"]]["text"])
