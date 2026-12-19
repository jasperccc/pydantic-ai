from types import SimpleNamespace

from app.repositories.run_repository import UsageTotals


class FakeDb:
    """替代 AsyncSession：只记录 commit/rollback 次数，refresh/flush 空操作。"""

    def __init__(self):
        self.commits = 0
        self.rollbacks = 0
        self.added = []

    def add(self, instance):
        self.added.append(instance)

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1

    async def flush(self):
        return None

    async def refresh(self, instance):
        return None


class FakeUserRepo:
    def __init__(self, users=None):
        self.users = users or {}

    async def get(self, user_id):
        return self.users.get(user_id)

    async def get_by_email(self, email):
        for user in self.users.values():
            if user.email == email:
                return user
        return None

    def create(self, *, id, email, password_hash, display_name):
        from datetime import UTC, datetime

        user = SimpleNamespace(
            id=id,
            email=email,
            password_hash=password_hash,
            display_name=display_name,
            role="user",
            is_active=True,
            created_at=datetime.now(UTC),
        )
        self.users[id] = user
        return user


class FakeAuthSessionRepo:
    def __init__(self):
        self.items = {}

    def create(self, *, id, user_id, token_hash, expires_at):
        from datetime import UTC, datetime

        auth_session = SimpleNamespace(
            id=id,
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            created_at=datetime.now(UTC),
        )
        self.items[token_hash] = auth_session
        return auth_session

    async def get_by_token_hash(self, token_hash):
        return self.items.get(token_hash)

    async def delete(self, auth_session):
        self.items.pop(auth_session.token_hash, None)


class FakeConversationRepo:
    def __init__(self):
        self.items = {}

    def create(self, *, id, user_id, title, model, workspace_ref, project_id=None):
        conversation = SimpleNamespace(
            id=id,
            user_id=user_id,
            title=title,
            model=model,
            project_id=project_id,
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

    async def get_for_user(self, conversation_id, user_id, *, for_update=False):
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

    async def list_by_project(self, project_id, *, for_update=False):
        return [
            c
            for c in self.items.values()
            if c.project_id == project_id and (for_update or c.status == "active")
        ]

    async def find_project_workspace_ref(self, project_id):
        for c in self.items.values():
            if (
                c.project_id == project_id
                and c.status == "active"
                and c.workspace_ref is not None
            ):
                return c.workspace_ref
        return None

    async def list_with_workspace_ref(self):
        return [
            c
            for c in self.items.values()
            if c.status == "active" and c.workspace_ref is not None
        ]

    async def delete(self, conversation):
        self.items.pop(conversation.id, None)


class FakeRunRepo:
    def __init__(self):
        self.items = {}

    def create(self, *, id, conversation_id, user_id, model, prompt_version="v1"):
        run = SimpleNamespace(
            id=id,
            conversation_id=conversation_id,
            user_id=user_id,
            model=model,
            prompt_version=prompt_version,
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

    async def list_by_project(self, project_id):
        return [
            r
            for r in self.items.values()
            if getattr(r, "project_id", None) == project_id
        ]

    async def delete_for_conversations(self, conversation_ids):
        for record in list(self.items.values()):
            if record.conversation_id in conversation_ids:
                await self.delete(record)

    async def delete(self, record):
        self.items.pop(record.id, None)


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
        self.remembered = []

    async def get(self, conversation_id, model=None, **kwargs):
        self.requested.append((conversation_id, model))
        if self.fail:
            raise RuntimeError("agent build failed")
        return SimpleNamespace(name="fake-agent")

    def remember(self, conversation_id, entry):
        self.remembered.append((conversation_id, entry))

    def drop(self, conversation_id):
        self.dropped.append(conversation_id)


class FakeApprovals:
    """替代 ApprovalService：记录调用，返回简单的 DeferredToolResults。"""

    def __init__(self):
        self.superseded = []
        self.prepared = []

    async def supersede_pending(self, conversation_id):
        self.superseded.append(conversation_id)

    async def prepare_results(self, conversation_id, user_id, answers):
        from pydantic_ai import DeferredToolResults

        self.prepared.append((conversation_id, user_id, answers))
        results = DeferredToolResults(
            approvals={answer.tool_call_id: answer.approved for answer in answers}
        )
        return results, []
