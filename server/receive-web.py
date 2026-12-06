#!/usr/bin/env python3
"""Forced SSH command for the unprivileged Web publisher."""
import fcntl
import hashlib
import os
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

LIMIT = 128 * 1024 * 1024


def receive(stream, root, command):
    match = re.fullmatch(r"(verify|publish) ([0-9a-f]{40}) ([0-9a-f]{64})", command)
    if not match:
        raise ValueError("expected a release operation, commit and archive digest")
    operation, commit, digest = match.groups()
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        work = Path(scratch)
        archive = work / "web.tar.gz"
        checksum = hashlib.sha256()
        with archive.open("wb") as output:
            while chunk := stream.read(65536):
                if output.tell() + len(chunk) > LIMIT:
                    raise ValueError("archive too large")
                checksum.update(chunk)
                output.write(chunk)
        if checksum.hexdigest() != digest:
            raise ValueError("incomplete or incorrect archive")

        release = work / "release"
        release.mkdir()
        size = 0
        with tarfile.open(archive, "r:gz") as package:
            for count, member in enumerate(package):
                relative = Path(member.name)
                if relative.is_absolute() or ".." in relative.parts or count > 10000:
                    raise ValueError("invalid archive")
                target = release / relative
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                size += member.size
                if not member.isreg() or size > LIMIT:
                    raise ValueError("invalid release file")
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.extractfile(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
        if not (release / "index.html").stat().st_size or not any((release / "assets").glob("*.js")):
            raise ValueError("missing Web entry point or assets")

        # The installation seeds live with the existing release before the first run.
        live = root / "live"
        if not live.is_symlink() or not (live / "index.html").is_file():
            raise ValueError("active Web release is missing")
        if operation == "publish":
            final = root / f"{commit}-{digest[:16]}"
            with (root / ".publish.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                if not final.exists():
                    release.rename(final)
                link = work / "next"
                link.symlink_to(final)
                link.replace(live)
        print(f"{operation} succeeded for {commit}")


if __name__ == "__main__":
    os.umask(0o022)
    receive(sys.stdin.buffer, Path(sys.argv[1]), os.environ.get("SSH_ORIGINAL_COMMAND", ""))
