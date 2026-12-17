import importlib.metadata
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from errbot.backends.base import Message
from errbot.utils import entry_point_plugins, find_roots

pytest_plugins = ["errbot.backends.test"]


class TestPackaging:
    def test_entry_point_registered(self):
        eps = importlib.metadata.entry_points(group="errbot.plugins")
        names = [ep.name for ep in eps]
        assert "stalkerbot" in names

        ep = next(ep for ep in eps if ep.name == "stalkerbot")
        plugin_cls = ep.load()
        assert plugin_cls.__name__ == "StalkerBot"

    def test_entry_point_discovers_plug_file(self):
        paths = entry_point_plugins("errbot.plugins")
        plug_files = [Path(p) / "stalkerbot.plug" for p in paths if (Path(p) / "stalkerbot.plug").exists()]
        assert plug_files, "Expected stalkerbot.plug to be discoverable via errbot.plugins entry point"

    def test_repo_root_discovers_plug_file(self):
        repo_root = Path(__file__).resolve().parent.parent
        roots = find_roots(str(repo_root))
        expected = str(repo_root / "src" / "stalkerbot")
        assert expected in roots


class TestStalkerBotCommands:
    def _plugin_module(self, testbot):
        plugin = testbot.bot.plugin_manager.plugins["StalkerBot"]
        return plugin, sys.modules[plugin.__class__.__module__]

    @staticmethod
    def _make_person(person, nick=None):
        from errbot.backends.test import TestPerson

        return TestPerson(person, nick=nick)

    def test_plugin_loads_and_shows_in_status(self, testbot):
        testbot.push_message("!status plugins")
        assert "StalkerBot" in testbot.pop_message()

    def test_help_lists_seen_command(self, testbot):
        testbot.push_message("!help StalkerBot")
        response = testbot.pop_message()
        assert "seen" in response
        assert "Find out when someone last said something." in response

    @pytest.mark.parametrize("cmd", ["!seen", "!seen   "])
    def test_seen_without_args(self, testbot, cmd):
        testbot.push_message(cmd)
        assert testbot.pop_message() == "Hmm... seen whom?"

    def test_seen_self_without_nick(self, testbot):
        requester = testbot.bot.sender.person
        testbot.push_message(f"!seen {requester}")
        assert testbot.pop_message() == "I can see you now"

    def test_seen_self_with_nick(self, testbot):
        original_sender = testbot.bot.sender
        testbot.bot.sender = self._make_person("alice@localhost", nick="alice")
        try:
            testbot.push_message("!seen alice")
            assert testbot.pop_message() == "I can see you now"
        finally:
            testbot.bot.sender = original_sender

    def test_seen_unknown_user(self, testbot):
        testbot.push_message("!seen ghost")
        assert testbot.pop_message() == "I have no record of ghost."

    def test_callback_message_records_user_with_nick(self, testbot):
        msg = Message(
            body="hello everyone",
            frm=self._make_person("alice@localhost", nick="alice"),
            to=testbot.bot.bot_identifier,
        )
        testbot.bot.callback_message(msg)

        testbot.push_message("!seen alice")
        response = testbot.pop_message()
        assert "I last saw 'alice'" in response
        assert "which said 'hello everyone'" in response

    def test_callback_message_records_user_without_nick(self, testbot):
        msg = Message(
            body="hey there",
            frm=self._make_person("bob@localhost"),
            to=testbot.bot.bot_identifier,
        )
        testbot.bot.callback_message(msg)

        testbot.push_message("!seen bob@localhost")
        response = testbot.pop_message()
        assert "I last saw 'bob@localhost'" in response
        assert "which said 'hey there'" in response

    def test_callback_message_updates_last_message(self, testbot):
        sender = self._make_person("charlie@localhost", nick="charlie")
        testbot.bot.callback_message(Message(body="first message", frm=sender, to=testbot.bot.bot_identifier))
        testbot.bot.callback_message(Message(body="second message", frm=sender, to=testbot.bot.bot_identifier))

        testbot.push_message("!seen charlie")
        response = testbot.pop_message()
        assert "which said 'second message'" in response
        assert "first message" not in response

    @pytest.mark.parametrize("empty_body", ["", None])
    def test_callback_message_ignores_empty_body(self, testbot, empty_body):
        plugin, _ = self._plugin_module(testbot)
        sender = self._make_person("dave@localhost", nick="dave")
        plugin.callback_message(Message(body=empty_body, frm=sender, to=testbot.bot.bot_identifier))

        testbot.push_message("!seen dave")
        assert testbot.pop_message() == "I have no record of dave."

    def test_seen_exact_time_formatting(self, testbot):
        plugin, mod = self._plugin_module(testbot)
        recorded_at = datetime(2025, 1, 15, 14, 30, 0)
        now = datetime(2025, 1, 15, 15, 35, 0)
        plugin["alice"] = {"time": recorded_at, "msg": "see you later"}

        with patch.object(mod, "datetime") as mock_datetime:
            mock_datetime.now.return_value = now
            testbot.push_message("!seen alice")
            response = testbot.pop_message()

        assert response == (
            "I last saw 'alice' 1 hours and 5 minutes ago (on Wednesday, Jan 15 at 14:30) which said 'see you later'"
        )
