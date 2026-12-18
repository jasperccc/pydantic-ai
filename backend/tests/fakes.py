from types import SimpleNamespace

from app.application.ports import UsageTotals


class FakeUserRepo:
    def __init__(self, users=None):
        self.users = users or {}

    async def get(self, user_id):
        return self.users.get(user_id)


class FakeConversationRepo:
    def __init__(self):
        self.items = {}

    def create(self, *, id, user_id, title, model, workspace_ref):
        conversation = SimpleNamespace(
            id=id,
            user_id=user_id,
            title=title,
            model=model,
            workspace_ref=workspace_ref,
            status="active",
            last_run_at=None,
            created_at=None,
            updated_at=None,
        )
        self.items[id] = conversation
        return conversation

    async def get(self, conversation_id):
        return self.items.get(conversation_id)

    async def get_for_user(self, conversation_id, user_id):
        conversation = self.items.get(conversation_id)
        if (
            conversation is None
            or conversation.user_id != user_id
            or conversation.status != "active"
        ):
            return None
        return conversation

    async def list_for_user(self, user_id, limit=100):
        return [c for c in self.items.values() if c.user_id == user_id][:limit]

    async def delete(self, conversation):
        self.items.pop(conversation.id, None)


class FakeRunRepo:
    def __init__(self):
        self.items = {}

    def create(self, *, id, conversation_id, user_id, model):
        run = SimpleNamespace(
            id=id,
            conversation_id=conversation_id,
            user_id=user_id,
            model=model,
            status="running",
            steps=0,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0,
            duration_ms=None,
            error_code=None,
            error_message=None,
            created_at=None,
            finished_at=None,
        )
        self.items[id] = run
        return run

    async def get(self, run_id):
        return self.items.get(run_id)

    async def list_by_conversation(self, conversation_id, limit=20):
        return [r for r in self.items.values() if r.conversation_id == conversation_id][
            :limit
        ]

    async def mark_running_cancelled(self, conversation_id, now):
        for run in self.items.values():
            if run.conversation_id == conversation_id and run.status == "running":
                run.status = "cancelled"
                run.error_code = "disconnected"
                run.finished_at = now

    async def usage_summary(self, conversation_id):
        return UsageTotals()


class FakeFileRepo:
    def __init__(self):
        self.items = {}

    def create(
        self,
        *,
        id,
        conversation_id,
        run_id,
        kind,
        path,
        filename,
        mime,
        size_bytes,
        sha256,
    ):
        record = SimpleNamespace(
            id=id,
            conversation_id=conversation_id,
            run_id=run_id,
            kind=kind,
            path=path,
            filename=filename,
            mime=mime,
            size_bytes=size_bytes,
            sha256=sha256,
            created_at=None,
            updated_at=None,
        )
        self.items[id] = record
        return record

    async def get(self, file_id):
        return self.items.get(file_id)

    async def list_by_conversation(self, conversation_id, kind=None):
        rows = [r for r in self.items.values() if r.conversation_id == conversation_id]
        if kind:
            rows = [r for r in rows if r.kind == kind]
        return sorted(rows, key=lambda r: (r.kind, r.path))

    async def delete(self, record):
        self.items.pop(record.id, None)


class FakeUoW:
    def __init__(self):
        self.users = FakeUserRepo()
        self.conversations = FakeConversationRepo()
        self.runs = FakeRunRepo()
        self.files = FakeFileRepo()
        self.commits = 0
        self.rollbacks = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1

    async def flush(self):
        return None

    async def refresh(self, instance):
        return None

    async def ping(self):
        return None


class FakeHistory:
    def __init__(self, messages=None, fail_delete=False):
        self.messages = messages or []
        self.fail_delete = fail_delete
        self.deleted = []
        self.loaded = []
        self._raw = object()

    @property
    def raw_store(self):
        return self._raw

    async def load_messages(self, conversation_id, scope):
        self.loaded.append((conversation_id, scope))
        return self.messages

    async def delete(self, conversation_id, scope):
        if self.fail_delete:
            raise RuntimeError("store down")
        self.deleted.append((conversation_id, scope))


class FakeAgents:
    def __init__(self, fail=False):
        self.fail = fail
        self.dropped = []
        self.requested = []

    async def get(self, conversation_id):
        self.requested.append(conversation_id)
        if self.fail:
            raise RuntimeError("agent build failed")
        return SimpleNamespace(name="fake-agent")

    def drop(self, conversation_id):
        self.dropped.append(conversation_id)
