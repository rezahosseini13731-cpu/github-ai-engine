from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import os
import re
import tempfile
from typing import Iterator, Sequence


_IMAGE_DIGEST = re.compile(r"^.+@sha256:[0-9a-f]{64}$")


@dataclass(frozen=True)
class SandboxPolicy:
    image_ref: str
    memory_limit_bytes: int = 2 * 1024 * 1024 * 1024
    cpu_limit: float = 1.0
    pids_limit: int = 128
    timeout_seconds: int = 300
    max_output_bytes: int = 1_000_000

    def __post_init__(self) -> None:
        if not _IMAGE_DIGEST.fullmatch(self.image_ref):
            raise ValueError("Sandbox image must be pinned by sha256 digest")
        if self.memory_limit_bytes < 128 * 1024 * 1024:
            raise ValueError("Sandbox memory limit is too small")
        if self.cpu_limit <= 0 or self.cpu_limit > 8:
            raise ValueError("Sandbox CPU limit must be greater than 0 and at most 8")
        if self.pids_limit < 16 or self.pids_limit > 1024:
            raise ValueError("Sandbox PID limit is outside the safe range")
        if self.timeout_seconds < 1 or self.timeout_seconds > 3600:
            raise ValueError("Sandbox timeout must be between 1 and 3600 seconds")


@dataclass(frozen=True)
class SandboxResult:
    exit_code: int | None
    output: str
    timed_out: bool


class DockerSandboxRunner:
    """Disposable Docker runner. It deliberately provides no network or secret injection."""

    def __init__(
        self, *, workspace_root: str | Path, policy: SandboxPolicy,
        client=None, container_uid: int | None = None, container_gid: int | None = None,
    ) -> None:
        raw_root = Path(workspace_root)
        if raw_root.is_symlink():
            raise ValueError("Workspace root cannot be a symlink")
        self.workspace_root = raw_root.resolve(strict=True)
        if not self.workspace_root.is_dir():
            raise ValueError("Workspace root must be a directory")
        self.policy = policy
        self.container_uid = os.getuid() if container_uid is None else container_uid
        self.container_gid = os.getgid() if container_gid is None else container_gid
        if self.container_uid <= 0 or self.container_gid < 0:
            raise ValueError("Sandbox containers must run as a non-root user with a valid group")
        if client is None:
            try:
                import docker
            except ImportError as exc:
                raise RuntimeError("Install the optional sandbox dependencies to use Docker") from exc
            client = docker.from_env()
        self.client = client

    @contextmanager
    def workspace(self) -> Iterator[Path]:
        with tempfile.TemporaryDirectory(prefix="job-", dir=self.workspace_root) as directory:
            path = Path(directory)
            if os.geteuid() == 0:
                os.chown(path, self.container_uid, self.container_gid)
            elif os.getuid() != self.container_uid or os.getgid() != self.container_gid:
                raise RuntimeError("Workspace owner must match the non-root sandbox UID/GID")
            os.chmod(path, 0o700)
            yield path

    def run(self, *, workspace: str | Path, command: Sequence[str]) -> SandboxResult:
        if not command or any(not isinstance(item, str) or not item or "\x00" in item for item in command):
            raise ValueError("Command must be a non-empty sequence of safe strings")
        workspace_path = Path(workspace)
        if workspace_path.is_symlink():
            raise ValueError("Workspace cannot be a symlink")
        workspace_path = workspace_path.resolve(strict=True)
        try:
            workspace_path.relative_to(self.workspace_root)
        except ValueError as exc:
            raise PermissionError("Workspace must be inside the configured workspace root") from exc
        if not workspace_path.is_dir():
            raise ValueError("Workspace must be a directory")
        stat = workspace_path.stat()
        if stat.st_uid != self.container_uid or stat.st_gid != self.container_gid:
            raise PermissionError("Workspace ownership does not match the sandbox user")

        container = None
        timed_out = False
        exit_code: int | None = None
        output = ""
        try:
            container = self.client.containers.run(
                image=self.policy.image_ref,
                command=list(command),
                detach=True,
                working_dir="/workspace",
                user=f"{self.container_uid}:{self.container_gid}",
                network_disabled=True,
                read_only=True,
                cap_drop=["ALL"],
                security_opt=["no-new-privileges:true"],
                mem_limit=self.policy.memory_limit_bytes,
                nano_cpus=int(self.policy.cpu_limit * 1_000_000_000),
                pids_limit=self.policy.pids_limit,
                tmpfs={"/tmp": "rw,noexec,nosuid,nodev,size=64m"},
                volumes={
                    str(workspace_path): {"bind": "/workspace", "mode": "rw"},
                },
                environment={
                    "HOME": "/tmp",
                    "TMPDIR": "/tmp",
                    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                },
                log_config={
                    "type": "json-file",
                    "config": {"max-size": "1m", "max-file": "1"},
                },
            )
            try:
                result = container.wait(timeout=self.policy.timeout_seconds)
                exit_code = int(result.get("StatusCode", 1))
            except Exception as exc:
                if exc.__class__.__name__ not in {"ReadTimeout", "Timeout", "TimeoutError"}:
                    raise
                timed_out = True
                try:
                    container.kill()
                except Exception:
                    pass
            raw_output = container.logs(stdout=True, stderr=True) or b""
            if isinstance(raw_output, bytes):
                raw_output = raw_output.decode("utf-8", errors="replace")
            output = str(raw_output)[: self.policy.max_output_bytes]
            return SandboxResult(exit_code=exit_code, output=output, timed_out=timed_out)
        finally:
            if container is not None:
                try:
                    container.remove(force=True)
                except Exception as exc:
                    raise RuntimeError("Sandbox container cleanup failed; quarantine this job host") from exc
