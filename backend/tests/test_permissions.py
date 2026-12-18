from pydantic_ai_harness.permissions import Permissions

from app.agents.permissions import (
    ASK_COMMAND_REASONS,
    READ_ONLY_RULES,
    build_permissions,
    command_reason,
)


def test_readonly_rules_allow_common_read_commands():
    allowed = {rule.command for rule in READ_ONLY_RULES}
    for command in ("ls", "cat", "grep", "git status"):
        assert command in allowed
    assert all(rule.verdict == "allow" for rule in READ_ONLY_RULES)


def test_command_reason_matches_dangerous_commands():
    assert "删除" in command_reason("rm -rf /workspace/outputs")
    assert "推送" in command_reason("git push origin main")
    assert "依赖" in command_reason("pip install pandas")
    assert "联网" in command_reason("curl https://example.com")
    assert "管理员" in command_reason("sudo apt-get update")
    assert command_reason("python3 -c 'print(1)'") == (
        "该命令可能删除文件、推送代码、安装依赖或访问网络，需要你确认"
    )
    # 每个默认审批模式都有中文原因
    assert len(ASK_COMMAND_REASONS) >= 8


def test_build_permissions_uses_auto_mode_and_shared_remembered_set():
    remembered = set()
    permissions = build_permissions(remembered)

    assert isinstance(permissions, Permissions)
    assert permissions.mode == "auto"
    assert permissions.remembered is remembered
    assert permissions.rules == READ_ONLY_RULES
    # 没有 ask/deny 的命令规则：普通复杂命令不会被一刀切地要求审批
    assert all(rule.verdict == "allow" for rule in permissions.rules)
