"""回放已记录的模型选工具与摘录结果，不访问外部 API。"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

scratch = tempfile.TemporaryDirectory()
os.environ["STATE_DIR"] = scratch.name
for name in ("BGE_PATH", "LLM_PATH", "GUIDE_API_KEY", "HSA_MODEL_URL"):
    os.environ.pop(name, None)

from engine import Assistant


class Replay(unittest.TestCase):
    def setUp(self):
        self.bot = Assistant()

    def test_failed_model(self):
        self.bot.llm = Mock(side_effect=RuntimeError("不可用"))
        out = self.bot.answer("纸质影像报告在哪里打印？", "fallback")
        self.assertEqual(out["trace"]["mode"], "离线降级")
        self.assertEqual(out["items"][0]["id"], "S01-20-1")

    def test_notice(self):
        out = self.bot.answer("怎样查询药品价格和收费标准？", "test-fee")
        self.assertIn("演示数据", out["notice"])
        self.assertIn("不构成诊疗建议", out["notice"])

    def test_replay(self):
        log = Path(__file__).resolve().parents[1]/"evidence"/"online-retest.jsonl"
        cases = [json.loads(s) for s in log.read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(cases), 40)
        for case in cases:
            with self.subTest(n=case["n"]):
                record = case["trace"]
                self.bot.llm = Mock(side_effect=[
                    {"tools":record.get("planner", [])}, record.get("extract", {})])
                out = self.bot.answer(case["question"], "replay-" + case["n"], True)
                self.assertEqual(len(out["items"]), 1)
                self.assertIn(case["anchor"], out["items"][0]["text"])
                if case["target"].startswith("S"):
                    self.assertEqual(out["items"][0]["id"], case["target"])
                else:
                    self.assertFalse(out["trace"]["calls"])
                    self.bot.llm.assert_not_called()
