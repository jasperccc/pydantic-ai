from types import SimpleNamespace

import pytest
from pydantic_ai.messages import WorkspaceRef

from app.sandbox.docker import DockerSandbox, _parse_created
from app.sandbox.refs import format_ref, parse_ref, ref_from_result


def test_format_and_parse_ref_round_trip():
    ref = WorkspaceRef(provider="docker", id="pydantic-ai-abc123")

    assert format_ref(ref) == "docker:pydantic-ai-abc123"
    assert parse_ref("docker:pydantic-ai-abc123") == ref


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "x",
        "00000000-0000-0000-0000-000000000001",
        "docker:",
        "docker:box:extra",
        "other:box",
    ],
)
def test_parse_ref_rejects_non_docker_or_legacy_values(value):
    assert parse_ref(value) is None


def test_ref_from_result_reads_workspace_ref():
    ref = WorkspaceRef(provider="docker", id="box")

    assert ref_from_result(SimpleNamespace(workspace=SimpleNamespace(ref=ref))) == ref
    assert ref_from_result(SimpleNamespace(workspace=SimpleNamespace(ref=None))) is None
    assert ref_from_result(SimpleNamespace()) is None


def test_docker_args_use_volume_subpath_when_configured():
    sandbox = DockerSandbox(
        image="workbench-sandbox:local",
        workspace_volume="pydantic-ai_workspaces",
        memory="1g",
        cpus="2",
        pids_limit=256,
    )

    assert sandbox.docker_args("cid-1") == [
        "--memory",
        "1g",
        "--cpus",
        "2",
        "--pids-limit",
        "256",
        "--mount",
        "type=volume,source=pydantic-ai_workspaces,target=/workspace,volume-subpath=cid-1",
    ]


def test_docker_args_bind_mount_when_no_volume(tmp_path):
    sandbox = DockerSandbox(image="img", workspace_root=tmp_path)

    args = sandbox.docker_args("cid-1")

    mount = args[args.index("--mount") + 1]
    assert (
        mount == f"type=bind,source={(tmp_path / 'cid-1').resolve()},target=/workspace"
    )


def test_capability_uses_sandbox_settings():
    sandbox = DockerSandbox(
        image="workbench-sandbox:local",
        workspace_volume="vol",
        allow_internet=False,
    )

    capability = sandbox.capability("cid-1")

    assert capability.image == "workbench-sandbox:local"
    assert capability.working_dir == "/workspace"
    assert capability.allow_internet_access is False
    assert "volume-subpath=cid-1" in " ".join(capability.docker_args)


def test_parse_created_handles_docker_format():
    parsed = _parse_created("2026-12-19 00:10:00 +0800 CST")

    assert parsed is not None
    assert parsed.utcoffset().total_seconds() == 8 * 3600
    assert _parse_created("garbage") is None
