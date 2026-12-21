import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.simulations import EpisodeDialogueRequest
from app.services import simulation_episode_service as episodes
from app.services.simulation_agent_tools import new_episode_state


class StudentSimulationDialogueTests(unittest.TestCase):
    def setUp(self):
        self.state = new_episode_state("student-test", "growth", "合作", "test")
        self.state["currentEvent"] = {
            "id": "event-test", "stage": 1, "title": "协商分工",
            "description": "团队需要分工", "choices": ["协商"],
            "npcRole": "导师", "npcGoal": "明确方案", "openingLine": "你的计划是什么？",
        }
        self.row = {"state": self.state, "agent_type": "storyline"}
        self.addCleanup(episodes.EPISODE_STORE.pop, self.state["episodeId"], None)

    def test_agent_question_restores_episode_and_saves_dialogue_without_advancing(self):
        with patch("app.services.agent_state_service.load_agent_state", return_value=self.row), patch("app.services.agent_state_service.save_agent_state") as save, patch.object(episodes, "_persist_episode"), patch.object(episodes, "should_try_real_llm", return_value=False):
            reply = episodes.talk_episode(self.state["episodeId"], EpisodeDialogueRequest(message="你最在意什么？"))
        self.assertIsNotNone(reply)
        self.assertEqual(reply.npc_role, "导师")
        self.assertEqual([m.speaker for m in reply.dialogue], ["user", "npc"])
        saved_state = save.call_args.args[3]
        self.assertEqual(saved_state["currentStage"], 1)
        self.assertEqual(saved_state["turns"], [])
        self.assertEqual(saved_state["dialogue"][0]["content"], "你最在意什么？")
        self.assertNotIn("ai_provider", reply.reply)

    def test_completed_episode_does_not_accept_question(self):
        self.state["status"] = "completed"
        with patch("app.services.agent_state_service.load_agent_state", return_value=self.row), patch("app.services.agent_state_service.save_agent_state") as save:
            reply = episodes.talk_episode(self.state["episodeId"], EpisodeDialogueRequest(message="继续？"))
        self.assertIsNone(reply)
        save.assert_not_called()

    def test_unknown_episode_returns_none(self):
        with patch("app.services.agent_state_service.load_agent_state", return_value=None):
            self.assertIsNone(episodes.talk_episode("missing-test-episode", EpisodeDialogueRequest(message="你好")))


if __name__ == "__main__":
    unittest.main()
