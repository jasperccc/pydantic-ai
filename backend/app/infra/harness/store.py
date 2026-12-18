from typing import Any

from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from pydantic_ai_harness.conversation_store import PostgresConversationStore


class HarnessConversationHistory:
    """把 Harness 的 PostgresConversationStore 适配成应用层端口，隔离 AI SDK 消息格式转换。"""

    def __init__(self, store: PostgresConversationStore) -> None:
        self._store = store

    @property
    def raw_store(self) -> PostgresConversationStore:
        return self._store

    async def load_messages(
        self, conversation_id: str, scope: str
    ) -> list[dict[str, Any]]:
        loaded = await self._store.load(conversation_id, scope=scope)
        if loaded is None:
            return []
        ui_messages = VercelAIAdapter.dump_messages(loaded.messages, sdk_version=6)
        return [
            m.model_dump(mode="json", by_alias=True, exclude_none=True)
            for m in ui_messages
        ]

    async def delete(self, conversation_id: str, scope: str) -> None:
        await self._store.delete(conversation_id, scope=scope)
