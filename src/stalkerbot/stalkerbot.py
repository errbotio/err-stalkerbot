from datetime import datetime

from errbot import BotPlugin, botcmd
from errbot.utils import format_timedelta


class StalkerBot(BotPlugin):
    @staticmethod
    def _get_username(identifier) -> str:
        return getattr(identifier, "nick", None) or getattr(identifier, "person", None) or str(identifier)

    def callback_message(self, msg):
        message = msg.body
        if not message:
            return

        username = self._get_username(msg.frm)
        self.log.debug("Recording presence of %s", username)

        self[username] = {
            "time": datetime.now(),
            "msg": message,
        }

    @botcmd
    def seen(self, msg, args):
        """Find out when someone last said something."""
        requester = self._get_username(msg.frm)
        username = str(args).strip()

        self.log.debug("%s looking for %s", requester, username)

        if not username:
            return "Hmm... seen whom?"

        if username == requester:
            return "I can see you now"

        try:
            record = self[username]
            last_seen = record["time"]
            last_msg = record["msg"]
            time_ago_relative = format_timedelta(datetime.now() - last_seen)
            time_ago = last_seen.strftime("%A, %b %d at %H:%M")
            return f"I last saw '{username}' {time_ago_relative} ago (on {time_ago}) which said '{last_msg}'"
        except KeyError:
            return f"I have no record of {username}."
