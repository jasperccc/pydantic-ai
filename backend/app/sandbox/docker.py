"""Docker 沙箱：封装 harness 的 `DockerContainer`。

每个会话一个容器，工作区目录（宿主机/卷里的 `<conversation_id>/`，含 inputs/ 与 outputs/）
挂到容器 `/workspace`：容器内看到的文件和后端读写的是同一份，上传/产物/下载不用同步。
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from pydantic_ai.messages import WorkspaceRef
from pydantic_ai.workspaces import WorkspaceUnavailableError
from pydantic_ai_harness.docker_container import DockerContainer

from app.core.config import settings

logger = logging.getLogger(__name__)

# harness 给 DockerContainer 创建的容器打的标签（pydantic_ai_harness.docker_container._backend._LABEL）
LABEL = "ai.pydantic.workspace"
CONTAINER_WORKDIR = "/workspace"


@dataclass(frozen=True)
class SandboxContainer:
    """本应用创建的容器（带 harness 标签）的概览，用于回收孤儿容器。"""

    name: str
    created_at: datetime | None


def _parse_created(value: str) -> datetime | None:
    """解析 `docker ps --format {{.CreatedAt}}`，形如 `2026-12-19 00:10:00 +0800 CST`。"""
    parts = value.split()
    if len(parts) < 3:
        return None
    try:
        return datetime.strptime(" ".join(parts[:3]), "%Y-%m-%d %H:%M:%S %z")
    except ValueError:
        return None


class DockerSandbox:
    """构造沙箱能力、销毁/检查容器、列出本应用创建的容器。"""

    def __init__(
        self,
        *,
        image: str,
        workspace_volume: str = "",
        workspace_root: Path | None = None,
        allow_internet: bool = False,
        memory: str = "2g",
        cpus: str = "1",
        pids_limit: int = 512,
        executable: str = "docker",
    ) -> None:
        self._image = image
        self._workspace_volume = workspace_volume
        self._workspace_root = workspace_root
        self._allow_internet = allow_internet
        self._memory = memory
        self._cpus = cpus
        self._pids_limit = pids_limit
        self._executable = executable

    @classmethod
    def from_settings(cls) -> DockerSandbox:
        return cls(
            image=settings.sandbox_image,
            workspace_volume=settings.sandbox_workspace_volume,
            workspace_root=settings.workspace_root,
            allow_internet=settings.sandbox_allow_internet,
            memory=settings.sandbox_memory,
            cpus=settings.sandbox_cpus,
            pids_limit=settings.sandbox_pids_limit,
        )

    @property
    def image(self) -> str:
        return self._image

    def workspace_mount(self, conversation_id: str) -> str:
        """只把该会话自己的目录挂进容器，容器看不到别的会话的工作区。"""
        if self._workspace_volume:
            return (
                f"type=volume,source={self._workspace_volume},"
                f"target={CONTAINER_WORKDIR},volume-subpath={conversation_id}"
            )
        if self._workspace_root is None:
            raise RuntimeError(
                "沙箱未配置工作区卷（SANDBOX_WORKSPACE_VOLUME）或工作区根目录"
            )
        source = (self._workspace_root / conversation_id).resolve()
        return f"type=bind,source={source},target={CONTAINER_WORKDIR}"

    def docker_args(self, conversation_id: str) -> list[str]:
        return [
            "--memory",
            self._memory,
            "--cpus",
            self._cpus,
            "--pids-limit",
            str(self._pids_limit),
            "--mount",
            self.workspace_mount(conversation_id),
        ]

    def capability(self, conversation_id: str) -> DockerContainer:
        """给某个会话的 Agent 用的 DockerContainer：没有 ref 时新建容器，带 ref 时挂回旧容器。"""
        return DockerContainer(
            image=self._image,
            working_dir=CONTAINER_WORKDIR,
            allow_internet_access=self._allow_internet,
            docker_args=self.docker_args(conversation_id),
            executable=self._executable,
        )

    def _operator(self) -> DockerContainer:
        # 不带 image 的 DockerContainer 只按 ref 挂接/删除容器
        return DockerContainer(executable=self._executable)

    async def destroy(self, ref: WorkspaceRef) -> None:
        await self._operator().destroy(ref)

    async def available(self, ref: WorkspaceRef) -> bool:
        """容器是否还在（停止的会被启动）；不在了返回 False，由调用方决定新建。"""
        backend = self._operator().backend(ref)
        try:
            await backend.working_dir()
        except WorkspaceUnavailableError:
            return False
        return True

    async def image_exists(self) -> bool:
        proc = await asyncio.create_subprocess_exec(
            self._executable,
            "image",
            "inspect",
            self._image,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        return await proc.wait() == 0

    async def list_containers(self) -> list[SandboxContainer]:
        """列出所有带 harness 标签的容器（包括已停止的）。"""
        proc = await asyncio.create_subprocess_exec(
            self._executable,
            "ps",
            "--all",
            "--filter",
            f"label={LABEL}=true",
            "--format",
            "{{.Names}}\t{{.CreatedAt}}",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(
                f"docker ps 失败：{err.decode('utf-8', 'replace').strip()}"
            )
        containers: list[SandboxContainer] = []
        for line in out.decode("utf-8", "replace").splitlines():
            name, _, created = line.partition("\t")
            if not name:
                continue
            containers.append(
                SandboxContainer(name=name, created_at=_parse_created(created))
            )
        return containers
