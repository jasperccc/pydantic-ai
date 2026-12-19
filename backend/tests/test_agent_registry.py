import pytest

from app.agents.registry import AgentRegistry
from app.core.config import settings


class FakeStorage:
    def __init__(self):
        self.ensured = []

    def ensure_workspace(self, conversation_id):
        self.ensured.append(conversation_id)


class FakeCapabilitySandbox:
    def capability(self, conversation_id):
        return f"workspace:{conversation_id}"


class FakeBudget:
    pass


@pytest.mark.asyncio
async def test_registry_rebuilds_agent_when_model_changes(monkeypatch):
    built = []

    def fake_build_agent(workspace, budget, remembered, model=None, **kwargs):
        built.append((workspace, model))
        return {"workspace": workspace, "model": model}

    monkeypatch.setattr("app.agents.registry.build_agent", fake_build_agent)
    registry = AgentRegistry(
        FakeStorage(), FakeBudget(), FakeCapabilitySandbox(), max_size=2
    )
    model_a = settings.default_model
    model_b = next(m for m in settings.model_options if m != model_a)

    first = await registry.get("c1", model_a)
    again = await registry.get("c1", model_a)
    switched = await registry.get("c1", model_b)

    assert first is again
    assert switched is not first
    assert [model for _, model in built] == [model_a, model_b]
    assert switched["model"] == model_b

    registry.drop("c1")
    await registry.get("c1", model_b)
    assert len(built) == 3


@pytest.mark.asyncio
async def test_registry_evicts_least_recently_used(monkeypatch):
    built = []

    def fake_build_agent(workspace, budget, remembered, model=None, **kwargs):
        built.append(workspace)
        return {"workspace": workspace}

    monkeypatch.setattr("app.agents.registry.build_agent", fake_build_agent)
    registry = AgentRegistry(
        FakeStorage(), FakeBudget(), FakeCapabilitySandbox(), max_size=2
    )

    await registry.get("c1", settings.default_model)
    await registry.get("c2", settings.default_model)
    await registry.get("c1", settings.default_model)  # c1 变为最近使用
    await registry.get("c3", settings.default_model)

    assert len(built) == 3
    assert list(registry._agents.keys()) == ["c1", "c3"]
