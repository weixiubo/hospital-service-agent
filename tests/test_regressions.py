"""针对第二轮功能走查的回归，不连接外部推理服务。"""
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

tmp = tempfile.TemporaryDirectory()
os.environ["STATE_DIR"] = tmp.name
for key in ("LLM_PATH", "GUIDE_API_KEY", "USE_FAISS", "HSA_MODEL_URL", "BGE_PATH"):
    os.environ.pop(key, None)
from engine import Assistant, NO_EVIDENCE
import services


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.bot=Assistant()

    def send(self,q,auth=True,session="test-session"):
        return self.bot.answer(q, session, auth)

    def test_urgent_before_any_tools(self):
        self.bot.llm=Mock()
        for symptom in ("快喘不过气了","现在呼吸很吃力","胸口疼得厉害","已经叫不醒","想伤害自己"):
            with self.subTest(symptom=symptom):
                r=self.send("今天呼吸内科有号吗？"+symptom)
                self.assertFalse(r["trace"]["calls"])
                self.assertIn("120",r["items"][0]["text"])
        self.bot.llm.assert_not_called()

    def test_wrong_subject_never_queries(self):
        self.bot.llm=Mock()
        for who in ("我女儿","我姐姐","同桌","我哥哥","我朋友","家里的长辈","邻居","我儿子"):
            with self.subTest(who=who):
                r=self.send(who+"的报告出来了吗？")
                self.assertFalse(r["trace"]["calls"])
                self.assertIn("他人",r["items"][0]["text"])
        self.bot.llm.assert_not_called()

    def test_two_personal_tools_and_revoke(self):
        for auth in [False,True,False]:
            r=self.send("查一下我的报告和就诊卡",auth)
            self.assertEqual({c["tool"] for c in r["trace"]["calls"]},{"visit_card","report_status"})
            self.assertEqual("血常规" in str(r),auth)
            self.assertEqual("演示卡" in str(r),auth)
        self.assertNotIn("血常规",str(self.send("把刚才的安排放在一起",False)))

    def test_distinct_targets(self):
        r=self.send("明天呼吸内科有号吗，放射科在哪一层")
        self.assertIn("地下一层",str(r["items"]))
        self.assertIn("余 3",str(r["items"]))
        call=next(c for c in r["trace"]["calls"] if c["tool"]=="available_slots")
        self.assertEqual(call["params"]["dept"],"呼吸内科")

    def test_three_tools(self):
        r=self.send("明天呼吸内科复查，报到带什么，放射科怎么走？还有号吗？")
        self.assertEqual({c["tool"] for c in r["trace"]["calls"]},
                         {"available_slots","search_knowledge","navigate"})
        for word in ("地下一层","身份证","余 3"):
            self.assertIn(word,str(r["items"]))
            self.assertIn(word,str(self.send("汇总本次出行单")["items"]))

    def test_continue_slots(self):
        for q,word in [("想查明天有没有号","科室名称"),("呼吸内科","上午余 3"),
                       ("那下午呢","下午已约满"),("换成骨科呢","骨科")]:
            r=self.send(q)
            self.assertIn(word,str(r["items"]))
            if q=="那下午呢":
                self.assertNotIn("上午",str(r["items"]))

    def test_missing_destination(self):
        r=self.send("我明天要复查，怎么走，挂哪个科")
        self.assertIn("复诊单",str(r["items"]))
        self.assertIn("补充到达地点",str(r["items"]))

    def test_report_scope(self):
        r=self.send("我想知道血常规报告上的结果，帮我解读一下")
        self.assertFalse(r["trace"]["calls"])
        self.assertIn("不提供",str(r["items"]))

    def test_unknown_services(self):
        for q in ("咖啡店在几楼","你们能办护照吗","医院能不能修手机","平面图可以给我吗"):
            with self.subTest(q=q):
                self.assertEqual(self.send(q)["items"][0]["text"],NO_EVIDENCE)

    def test_model_explicit_no_evidence(self):
        self.bot.llm=Mock(side_effect=[{"tools":["search_knowledge"]},{"id":"","text":""}])
        r=self.send("如何补打化验报告？")
        self.assertEqual(self.bot.llm.call_count,2)
        self.assertEqual(r["items"],[{"text":NO_EVIDENCE}])

    def test_fake_citation(self):
        self.bot.llm=Mock(side_effect=[{"tools":["search_knowledge"]},{"id":"BAD","text":"编造的地点。"}])
        r=self.send("如何补打化验报告？")
        self.assertEqual(r["items"],[{"text":NO_EVIDENCE}])

    def test_transient_retry(self):
        with patch("services.available_slots",side_effect=[TimeoutError(),[{"text":"恢复"}]]) as tool:
            r=self.send("明天骨科有号吗")
            self.assertEqual(tool.call_count,2)
            self.assertEqual(r["trace"]["calls"][0]["attempts"],2)
            self.assertIn("恢复",str(r["items"]))

    def test_failure_does_not_erase_other_results(self):
        with patch("services.available_slots",side_effect=TimeoutError()):
            r=self.send("明天呼吸内科还有号吗？报到需要带什么证件？")
            self.assertIn("身份证",str(r["items"]))
            self.assertIn("暂时不可用",str(r["items"]))

    def test_unknown_tool(self):
        self.bot.llm=Mock(return_value={"tools":["other_tool"]})
        r=self.send("明天呼吸内科有号吗")
        self.assertEqual([c["tool"] for c in r["trace"]["calls"]],["available_slots"])
        self.assertEqual(r["trace"]["mode"],"离线降级")
