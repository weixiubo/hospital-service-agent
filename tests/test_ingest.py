"""验证资料校验失败时不会改写已有问答文件。"""
import csv
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ingest


class ImportCases(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "documents").mkdir()
        self.old_file = self.root / "faq.json"
        self.old_file.write_text("{}", encoding="utf8")
        self.doc = self.root / "documents" / "guide.txt"
        self.doc.write_text("门诊｜在哪里建档？｜自助机。", encoding="utf8")
        self.manifest = self.root / "sources.csv"
        change = patch.object(ingest, "ROOT", self.root)
        change.start()
        self.addCleanup(change.stop)

    def register(self, duplicate=False):
        digest = hashlib.sha256(self.doc.read_bytes()).hexdigest()
        with self.manifest.open("w", newline="", encoding="utf8") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "url", "file", "sha256"])
            writer.writerow(["S01", "https://example.org/a", self.doc.name, digest])
            if duplicate:
                writer.writerow(["S01", "https://example.org/b", "other.txt", digest])

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            ingest.build()
        self.assertEqual(self.old_file.read_text(encoding="utf8"), "{}")

    def test_duplicate_id(self):
        self.register(duplicate=True)
        self.reject("id.*重复")

    def test_wrong_digest(self):
        self.register()
        self.doc.write_text("已修改", encoding="utf8")
        self.reject("资料版本变化")

    def test_invalid_row(self):
        self.doc.write_text("门诊｜缺少回答", encoding="utf8")
        self.register()
        self.reject("guide.txt 第 1 条")

    def test_empty_document(self):
        self.doc.write_text(" ", encoding="utf8")
        self.register()
        self.reject("未识别到问答")

    def test_overlap_and_boundaries(self):
        text = "甲" * 160 + "。" + "乙" * 140
        first, second = list(ingest.split(text))
        self.assertEqual(first, text[:161])
        self.assertEqual(first + second[40:], text)
        self.assertEqual(second[:40], first[-40:])
        self.assertEqual(list(ingest.split("甲" * 240)), ["甲" * 240])
        with self.assertRaises(ValueError):
            list(ingest.split(text, limit=40, overlap=40))
