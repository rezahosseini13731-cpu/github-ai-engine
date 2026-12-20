from pathlib import Path
import os

import pytest

from app.sandbox.docker_runner import DockerSandboxRunner, SandboxPolicy


IMAGE = "registry.example/sandbox@sha256:" + "a" * 64


class FakeContainer:
    def __init__(self, *, timeout: bool = False):
        self.timeout = timeout
        self.killed = False
        self.removed = False
        self.remove_error = False

    def wait(self, timeout: int):
        if self.timeout:
            raise TimeoutError("synthetic timeout")
        return {"StatusCode": 0}

    def logs(self, stdout: bool, stderr: bool):
        return b"synthetic output"

    def kill(self):
        self.killed = True

    def remove(self, force: bool):
        if self.remove_error:
            raise RuntimeError("synthetic cleanup failure")
        self.removed = force


class FakeContainers:
    def __init__(self, container: FakeContainer):
        self.container = container
        self.kwargs = None

    def run(self, **kwargs):
        self.kwargs = kwargs
        return self.container


class FakeDocker:
    def __init__(self, container: FakeContainer):
        self.containers = FakeContainers(container)


def test_sandbox_enforces_container_security_flags(tmp_path: Path) -> None:
    container = FakeContainer()
    docker = FakeDocker(container)
    runner = DockerSandboxRunner(
        workspace_root=tmp_path, policy=SandboxPolicy(IMAGE),
        client=docker, container_uid=os.getuid(), container_gid=os.getgid(),
    )
    with runner.workspace() as workspace:
        result = runner.run(workspace=workspace, command=["python", "-V"])
        kwargs = docker.containers.kwargs
        assert result.exit_code == 0 and result.output == "synthetic output"
        assert kwargs["network_disabled"] is True
        assert kwargs["read_only"] is True
        assert kwargs["cap_drop"] == ["ALL"]
        assert kwargs["security_opt"] == ["no-new-privileges:true"]
        assert kwargs["user"] == f"{os.getuid()}:{os.getgid()}"
        assert kwargs["pids_limit"] == 128
        assert set(kwargs["environment"]) == {"HOME", "TMPDIR", "PATH"}
        assert kwargs["volumes"][str(workspace)]["bind"] == "/workspace"
        assert "docker.sock" not in str(kwargs["volumes"])
    assert container.removed is True


def test_sandbox_timeout_kills_and_removes_container(tmp_path: Path) -> None:
    container = FakeContainer(timeout=True)
    runner = DockerSandboxRunner(
        workspace_root=tmp_path, policy=SandboxPolicy(IMAGE),
        client=FakeDocker(container), container_uid=os.getuid(), container_gid=os.getgid(),
    )
    with runner.workspace() as workspace:
        result = runner.run(workspace=workspace, command=["python", "-c", "pass"])
    assert result.timed_out is True
    assert container.killed is True
    assert container.removed is True


def test_sandbox_rejects_unpinned_image() -> None:
    with pytest.raises(ValueError, match="pinned by sha256"):
        SandboxPolicy("registry.example/sandbox:latest")


def test_sandbox_rejects_workspace_outside_root(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-workspace"
    outside.mkdir(exist_ok=True)
    runner = DockerSandboxRunner(
        workspace_root=tmp_path, policy=SandboxPolicy(IMAGE),
        client=FakeDocker(FakeContainer()), container_uid=10001, container_gid=10001,
    )
    with pytest.raises(PermissionError, match="inside"):
        runner.run(workspace=outside, command=["true"])


def test_sandbox_rejects_root_container_user(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="non-root"):
        DockerSandboxRunner(
            workspace_root=tmp_path, policy=SandboxPolicy(IMAGE),
            client=FakeDocker(FakeContainer()), container_uid=0, container_gid=0,
        )


def test_sandbox_cleanup_failure_is_not_silenced(tmp_path: Path) -> None:
    container = FakeContainer()
    container.remove_error = True
    runner = DockerSandboxRunner(
        workspace_root=tmp_path, policy=SandboxPolicy(IMAGE),
        client=FakeDocker(container), container_uid=os.getuid(), container_gid=os.getgid(),
    )
    with runner.workspace() as workspace:
        with pytest.raises(RuntimeError, match="cleanup failed"):
            runner.run(workspace=workspace, command=["true"])
