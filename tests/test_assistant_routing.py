import unittest

from backend.services.assistant_agent import CHAT_INTENT, SOC_INTENT, AssistantAgent
from backend.services.providers.offline_provider import OfflineProvider


class AssistantRoutingTests(unittest.TestCase):
    def setUp(self):
        self.agent = AssistantAgent()
        self.agent._providers = [OfflineProvider()]
        self.agent.reset_memory()

    def test_casual_chat_does_not_use_soc_context(self):
        res = self.agent.reply(
            "hello",
            {
                "tone": "pro",
                "trust": {"focus_user": "ghost_01", "trust_score": 12},
                "alerts": [{"event_id": "evt-1", "status": "CRITICAL THREAT"}],
            },
        )

        self.assertEqual(res["intent"], CHAT_INTENT)
        self.assertEqual(
            res["answer"],
            "Hey. I can help explain GhostRanger, the dashboard, trust scores, alerts, simulations, or SOC actions.",
        )
        self.assertFalse(res["grounded"])
        self.assertEqual(res["evidence_refs"], [])

    def test_math_chat_does_not_trigger_soc_empty_state(self):
        res = self.agent.reply("whats 5+5", {"tone": "simple"})

        self.assertEqual(res["intent"], CHAT_INTENT)
        self.assertEqual(res["answer"], "10")
        self.assertNotIn("telemetry", res["answer"].lower())

    def test_soc_question_uses_soc_intent(self):
        res = self.agent.reply(
            "show trust score",
            {
                "tone": "pro",
                "trust": {"focus_user": "ghost_01", "trust_score": 88},
                "alerts": [],
                "activity": [{"event_id": "evt-2", "user_id": "ghost_01", "trust_score": 88}],
            },
        )

        self.assertEqual(res["intent"], SOC_INTENT)
        self.assertTrue(res["grounded"])
        self.assertIn("Trust(ghost_01)=88", res["answer"])

    def test_classifier_examples(self):
        self.assertEqual(AssistantAgent.classify_intent("hey"), CHAT_INTENT)
        self.assertEqual(AssistantAgent.classify_intent("why is this suspicious"), SOC_INTENT)
        self.assertEqual(AssistantAgent.classify_intent("show trust score"), SOC_INTENT)


if __name__ == "__main__":
    unittest.main()
