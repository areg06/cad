"""Live assistant-turn binding; independent of Qt and native document objects."""

from dataclasses import dataclass


@dataclass
class TurnScope:
    session_id: str
    revision_id: str
    invalid_reason: str = ""
    client_id: str | None = None

    def invalidate(self, reason):
        if not self.invalid_reason:
            self.invalid_reason = reason

    def check(self, session_id, revision_id):
        if session_id != self.session_id:
            self.invalidate("Active document changed; start a new turn")
        elif revision_id != self.revision_id:
            self.invalidate("Project changed outside this turn; start a new turn")
        return self.invalid_reason

    def advance(self, revision_id):
        if not self.invalid_reason:
            self.revision_id = revision_id
