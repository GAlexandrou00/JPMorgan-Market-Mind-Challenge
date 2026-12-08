"""Agents SDK Session adapter over durable local SQLite history.

SDK additions are staged for one attempt. Application completion commits the
visible/tool history atomically, so failed partial streams never become answers.
"""

import copy


class AttemptSession:
    session_settings = None

    def __init__(self, store, session_id):
        self.store, self.session_id = store, session_id
        self.staged = []

    async def get_items(self, limit=None):
        if limit is not None:
            raise ValueError(
                "Silent history truncation is disabled. Review compaction explicitly."
            )
        from .routing import sdk_items

        return copy.deepcopy(sdk_items(self.store.history(self.session_id)))

    async def add_items(self, items):
        self.staged.extend(
            copy.deepcopy(i) for i in items if i.get("type") != "reasoning"
        )

    async def pop_item(self):
        return self.staged.pop() if self.staged else None

    async def clear_session(self):
        raise ValueError("A model attempt cannot erase durable conversation history")
