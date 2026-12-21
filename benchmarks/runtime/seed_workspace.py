"""Safely stream a bounded tar archive into the writable benchmark workspace.

This runs inside the candidate container as its unprivileged user. It avoids
Docker's copy-to-container archive API, which cannot write through a read-only
container rootfs even when the destination is a writable tmpfs mount.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import sys
import tarfile

WORKSPACE = Path("/workspace").resolve()
MAX_TOTAL_FILE_BYTES = 1_048_576


def main() -> None:
    total_bytes = 0
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as archive:
        for member in archive:
            target = (WORKSPACE / member.name).resolve()
            if target != WORKSPACE and WORKSPACE not in target.parents:
                raise SystemExit("Rejected archive member outside workspace.")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile():
                raise SystemExit("Rejected non-regular archive member.")
            total_bytes += member.size
            if total_bytes > MAX_TOTAL_FILE_BYTES:
                raise SystemExit("Workspace seed archive exceeds size limit.")
            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                raise SystemExit("Could not read archive member.")
            with target.open("xb") as destination:
                shutil.copyfileobj(source, destination)


if __name__ == "__main__":
    main()
