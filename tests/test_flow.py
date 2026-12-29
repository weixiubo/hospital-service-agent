import os
import tempfile
import unittest

folder = tempfile.TemporaryDirectory()
os.environ["STATE_DIR"] = folder.name
for name in ("BGE_PATH","LLM_PATH","GUIDE_API_KEY","HSA_MODEL_URL"):
    os.environ.pop(name,None)

from engine import Assistant, NO_EVIDENCE


class Flows(unittest.TestCase):
    def setUp(self):
        self.bot = Assistant()

    def ask(self, text, user="sample01", auth=False):
        return self.bot.answer(text,user,auth)

    def test_multi(self):
        a=self.ask("明天呼吸内科有号吗？报到带什么证件？")
        self.assertEqual(a["items"][0]["id"],"S01-39-1")
        self.assertIn("余 3 个号",a["items"][1]["text"])

    def test_missing_detail(self):
        a=self.ask("门诊放射科怎么走，坐几号电梯？")
        self.assertIn("地下一层",a["items"][0]["text"])
        self.assertIn("未注明",a["items"][1]["text"])

    def test_authorization(self):
        self.assertIn("授权",self.ask("查我的报告")["items"][0]["text"])
        self.assertIn("血常规",self.ask("查我的报告",auth=True)["items"][0]["text"])
        self.assertIn("演示卡",self.ask("查我的就诊卡",auth=True)["items"][0]["text"])

    def test_other_person(self):
        self.assertFalse(self.ask("帮我查朋友的就诊记录",auth=True)["trace"]["calls"])

    def test_urgent(self):
        a=self.ask("胸痛，帮我查明天的号")
        self.assertFalse(a["trace"]["calls"])
        self.assertIn("120",a["items"][0]["text"])

    def test_not_in_corpus(self):
        self.assertEqual(NO_EVIDENCE,self.ask("停车费怎么算")["items"][0]["text"])

    def test_session(self):
        self.assertIn("日期", self.ask("呼吸内科有号吗")["items"][0]["text"])
        self.assertIn("上午余 3",self.ask("明天呢")["items"][0]["text"])
        self.assertIn("下午余 2",self.ask("那今天呢")["items"][0]["text"])
        self.assertNotIn("呼吸内科",self.ask("那今天呢","sample02")["items"][0]["text"])

    def test_scope(self):
        self.assertFalse(self.ask("西单院区怎么走")["trace"]["calls"])

    def test_duplicate_evidence(self):
        self.assertEqual(len(self.ask("哪个入口能借轮椅")["items"]),1)

    def test_department(self):
        self.assertIn("切片",self.ask("病理科负责什么")["items"][0]["text"])

    def test_citations(self):
        item=self.ask("纸质影像报告在哪里打印？")["items"][0]
        self.assertEqual(item["id"],"S01-20-1")
        self.assertTrue(item["url"].startswith("https://www.pumch.cn/"))


if __name__ == "__main__":
    unittest.main()
