"""权限规则：只读命令自动放行；危险命令、装包、联网下载、git push 需要用户确认。"""

from __future__ import annotations

import re
from collections.abc import MutableSet

from pydantic_ai_harness.permissions import (
    PermissionRule,
    Permissions,
    RememberedApproval,
)

# 只读命令：显式放行（'auto' 模式下本来也放行，这里把意图写清楚，模式收紧时仍直接通过）
READ_ONLY_RULES: list[PermissionRule] = [
    PermissionRule("allow", command=cmd)
    for cmd in (
        "ls",
        "pwd",
        "cat",
        "head",
        "tail",
        "wc",
        "grep",
        "rg",
        "git status",
        "git diff",
        "git log",
        "python --version",
        "node --version",
    )
]

# 与 Permissions 默认的 ask_commands 对应，给出卡片上展示的中文原因
ASK_COMMAND_REASONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\brm\s+(-\S*[rRf]|--recursive\b|--force\b)"),
        "递归或强制删除文件，删除后无法恢复",
    ),
    (re.compile(r"\bgit\s+push\b"), "把提交推送到远程仓库"),
    (re.compile(r"\bgit\s+(reset\s+--hard|clean)\b"), "丢弃或清理本地未提交的修改"),
    (re.compile(r"\bsudo\b"), "以管理员权限执行命令"),
    (
        re.compile(r"\b(curl|wget|ssh|scp|sftp|rsync|ftp|telnet|nc|ncat)\b"),
        "联网下载或访问外部地址",
    ),
    (
        re.compile(
            r"\b(pip3?|npm|pnpm|yarn|gem|cargo|brew|apt|apt-get)\s+(install|add)\b"
        ),
        "安装依赖包",
    ),
    (
        re.compile(r"\buv\s+(add|pip\s+install|tool\s+install)\b"),
        "安装 Python 依赖包",
    ),
    (re.compile(r"\b(mkfs|dd)\b"), "底层磁盘写入，可能破坏数据"),
)

DEFAULT_COMMAND_REASON = "该命令可能删除文件、推送代码、安装依赖或访问网络，需要你确认"


def command_reason(command: str) -> str:
    """按命令内容给出中文审批原因（没有命中时用通用说明）。"""
    for pattern, reason in ASK_COMMAND_REASONS:
        if pattern.search(command):
            return reason
    return DEFAULT_COMMAND_REASON


def build_permissions(
    remembered: MutableSet[RememberedApproval] | None = None,
) -> Permissions:
    """'auto' 模式：工作区内读写自动放行，命中 ask_commands 的操作走审批。"""
    return Permissions(
        mode="auto",
        rules=READ_ONLY_RULES,
        remembered=remembered if remembered is not None else set(),
    )
