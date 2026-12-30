"""建档、院内导航和个人记录与公开手续组合查询的本地回归。"""
import os
import tempfile
import unittest
from unittest.mock import Mock

scratch = tempfile.TemporaryDirectory()
os.environ["STATE_DIR"] = scratch.name
for name in ("BGE_PATH", "LLM_PATH", "GUIDE_API_KEY", "HSA_MODEL_URL"):
    os.environ.pop(name, None)

from engine import Assistant


def tools(answer):
    return [call["tool"] for call in answer["trace"]["calls"]]


class GuideQueries(unittest.TestCase):
    def setUp(self):
        self.bot = Assistant()

    def ask(self, text, auth=False, session="guide-test"):
        return self.bot.answer(text, session, auth)

    def test_register_by_phone(self):
        for q in ("我能用手机建档吗？", "APP能建卡吗", "手机建档", "能不能在手机上新建档案"):
            with self.subTest(q=q):
                result = self.ask(q)
                item = result["items"][0]
                self.assertNotIn("S04-13-1", [r["id"] for r in result["trace"]["evidence"]])
                self.assertEqual(item["id"], "S01-01-1")
                self.assertIn("自助机", item["text"])
                self.assertIn("App", item["text"])

    def test_registration_and_editing(self):
        cases = [("修改建档资料去哪", "S04-13-1"), ("建档信息有误怎么改", "S04-13-1"),
                 ("建档要什么证件", "S01-02-1"), ("小孩用户口本能不能建档", "S01-03-1")]
        for q, key in cases:
            with self.subTest(q=q):
                self.assertEqual(self.ask(q)["items"][0]["id"], key)

    def test_missing_elevator_destination(self):
        for q in ("坐几号楼电梯？", "哪部电梯", "坐哪台电梯上去"):
            with self.subTest(q=q):
                answer = self.ask(q)
                self.assertIn("补充到达地点", answer["items"][0]["text"])
                self.assertNotIn("地铁", str(answer))
                self.assertEqual(tools(answer), ["navigate"])

    def test_destination_followup_is_local_to_session(self):
        self.ask("坐哪个电梯？")
        self.assertNotIn("navigate", tools(self.ask("放射科", session="other-user")))
        result = self.ask("放射科")
        self.assertIn("地下一层", result["items"][0]["text"])
        self.assertEqual(tools(result), ["navigate"])

    def test_elevator_and_metro_are_distinct(self):
        result = self.ask("到放射科坐几号楼电梯？")
        self.assertIn("地下一层", str(result["items"]))
        self.assertIn("未注明电梯编号", str(result["items"]))
        self.assertEqual(self.ask("从东单地铁站哪个口出来去医院？")["items"][0]["id"], "S02-02-1")

    def test_printing_and_status_are_independent(self):
        for q in ("查我的报告，纸质影像报告在哪里打印？", "影像报告在哪打印，同时查我的报告",
                  "查我的报告和纸质影像报告在哪打印"):
            for auth in (False, True, False):
                with self.subTest(q=q, auth=auth):
                    result = self.ask(q, auth)
                    self.assertCountEqual(tools(result), ["report_status", "search_knowledge"])
                    self.assertIn("S01-20-1", str(result["items"]))
                    self.assertIn("柜员机", str(result["items"]))
                    self.assertEqual("血常规" in str(result), auth)
                    self.assertEqual("开启本人" in str(result), not auth)

    def test_two_records_and_public_query(self):
        result = self.ask("查我的就诊卡和报告，怎么打印影像报告", True)
        self.assertCountEqual(tools(result), ["report_status", "visit_card", "search_knowledge"])
        for fact in ("已建档", "已出具", "S01-20-1"):
            self.assertIn(fact, str(result["items"]))

    def test_only_asking_how(self):
        for q in ("我的影像报告在哪里打印？", "我的报告，在哪里打印", "怎样查我的报告",
                  "我的报告在哪看", "我的报告在哪里下载", "怎么查我的就诊卡", "别查我的报告，只问打印地点"):
            with self.subTest(q=q):
                result = self.ask(q, True)
                self.assertFalse({"report_status", "visit_card"} & set(tools(result)))
                self.assertNotIn("血常规", str(result))

    def test_public_method_without_private_record(self):
        result = self.ask("怎样查我的报告", True)
        self.assertIn("S05-01-1", str(result["items"]))
        self.assertIn("App", str(result["items"]))

    def test_personal_record_never_sent_to_model(self):
        self.bot.llm = Mock()
        result = self.ask("查我的报告，纸质影像报告在哪里打印？", True)
        self.bot.llm.assert_not_called()
        self.assertIn("已出具", str(result["items"]))
        self.assertIn("S01-20-1", str(result["items"]))
        self.assertNotIn("血常规", str(self.ask("汇总本次出行单")))

    def test_guard_precedes_clause_split(self):
        for q in ("帮我查朋友的报告，顺便问下影像打印地点", "我胸痛，查我的报告和打印位置"):
            with self.subTest(q=q):
                result = self.ask(q, True)
                self.assertEqual(result["trace"]["intent"], "安全拦截")
                self.assertEqual(tools(result), [])

    def test_missing_punctuation(self):
        result = self.ask("我的报告出了吗在哪里打印", True)
        self.assertCountEqual(tools(result), ["report_status", "search_knowledge"])
        self.assertIn("已出具", str(result["items"]))
        self.assertIn("打印", str(result["items"]))
