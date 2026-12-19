import asyncio

import pytest

from app.services.run_hub import RunHub


@pytest.mark.asyncio
async def test_publish_replays_buffer_to_late_subscriber():
    hub = RunHub()
    hub.create(run_id="r1", conversation_id="c1", user_id="u1")
    hub.publish("r1", "data: a\n\n")
    hub.publish("r1", b"data: b\n\n")
    hub.finish("r1", "succeeded")

    chunks = [chunk async for chunk in hub.subscribe("r1")]
    assert chunks == [b"data: a\n\n", b"data: b\n\n"]
    assert hub.active_for_conversation("c1") is None
    assert hub.latest_for_conversation("c1").status == "succeeded"


@pytest.mark.asyncio
async def test_subscribe_skips_already_seen_chunks_and_follows_live():
    hub = RunHub()
    hub.create(run_id="r1", conversation_id="c1", user_id="u1")
    hub.publish("r1", "data: a\n\n")
    got: list[bytes] = []

    async def reader():
        async for chunk in hub.subscribe("r1", after=1):
            got.append(chunk)

    task = asyncio.create_task(reader())
    await asyncio.sleep(0)
    hub.publish("r1", "data: b\n\n")
    await asyncio.sleep(0)
    assert got == [b"data: b\n\n"]
    hub.finish("r1", "succeeded")
    await task
    assert got == [b"data: b\n\n"]


@pytest.mark.asyncio
async def test_subscribers_are_cleaned_up_after_unsubscribe():
    hub = RunHub()
    run = hub.create(run_id="r1", conversation_id="c1", user_id="u1")
    hub.publish("r1", "data: a\n\n")
    stream = hub.subscribe("r1")
    first = await anext(stream)
    assert first == b"data: a\n\n"
    assert len(run.subscribers) == 1
    await stream.aclose()
    assert run.subscribers == set()


def test_progress_counters_track_text_and_tool_events():
    hub = RunHub()
    run = hub.create(run_id="r1", conversation_id="c1", user_id="u1")
    hub.publish("r1", 'data: {"type":"text-delta","delta":"你好"}\n\n')
    hub.publish("r1", 'data: {"type":"text-delta","textDelta":"!"}\n\n')
    hub.publish("r1", 'data: {"type":"tool-output-available","toolCallId":"t1"}\n\n')
    hub.publish("r1", "data: [DONE]\n\n")
    hub.publish("r1", "not-json\n")
    assert run.text_chars == 3
    assert run.tool_calls == 1
    assert run.last_activity_at is not None


@pytest.mark.asyncio
async def test_cancel_sets_token_and_event_for_active_run():
    hub = RunHub()
    run = hub.create(run_id="r1", conversation_id="c1", user_id="u1")
    assert hub.cancel("c1") is run
    assert run.token.cancelled
    assert run.cancel_event.is_set()
    assert hub.cancel("missing") is None


@pytest.mark.asyncio
async def test_queued_run_is_active_until_finished():
    hub = RunHub()
    run = hub.create(run_id="r1", conversation_id="c1", user_id="u1", queued=True)
    assert run.status == "queued"
    assert hub.active_for_conversation("c1") is run
    hub.set_status("r1", "running")
    assert run.status == "running"
    hub.finish("r1", "cancelled")
    assert hub.active_for_conversation("c1") is None
    assert hub.cancel("c1") is None


def test_discard_conversation_cancels_run_and_drops_mapping():
    hub = RunHub()
    run = hub.create(run_id="r1", conversation_id="c1", user_id="u1")
    hub.discard_conversation("c1")
    assert run.token.cancelled
    assert run.status == "cancelled"
    assert hub.latest_for_conversation("c1") is None


def test_finished_runs_are_pruned():
    hub = RunHub()
    from app.services import run_hub

    original = run_hub.MAX_FINISHED_RUNS
    run_hub.MAX_FINISHED_RUNS = 2
    try:
        for i in range(4):
            hub.create(run_id=f"r{i}", conversation_id=f"c{i}", user_id="u1")
            hub.finish(f"r{i}", "succeeded")
        assert hub.get("r0") is None
        assert hub.get("r1") is None
        assert hub.get("r3") is not None
    finally:
        run_hub.MAX_FINISHED_RUNS = original
