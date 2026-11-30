"""Bounded regular-file input and atomic UTF-8 output."""

import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile

MAX_INPUT_BYTES = 16777216


def read_bytes(path, limit=MAX_INPUT_BYTES):
    """Follow an explicitly selected input link, but never block on a FIFO."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("input must be a regular file")
        if info.st_size > limit:
            raise ValueError("input exceeds size limit")
        # File.read(n) reserves space for n even when EOF is much earlier.
        # Bound every allocation and still detect growth after fstat.
        parts, total = [], 0
        while total <= limit:
            part = stream.read(min(64 * 1024, limit - total + 1))
            if not part:
                return b"".join(parts)
            total += len(part)
            if total > limit:
                raise ValueError("input exceeds size limit")
            parts.append(part)
        raise ValueError("input exceeds size limit")


def read_stream(stream, limit=MAX_INPUT_BYTES):
    """Bound binary or embedded text-only stdin, including encoded size."""
    parts, total = [], 0
    while True:
        part = stream.read(min(64 * 1024, limit - total + 1))
        if not part:
            return part.join(parts)
        total += len(part.encode("utf-8")) if isinstance(part, str) else len(part)
        if total > limit:
            raise ValueError("input exceeds size limit")
        parts.append(part)


def atomic_write(path, text):
    """Replace an output directory entry without following links or truncation."""
    destination = Path(path)
    data = text.encode("utf-8")  # Validate before creating or replacing anything.
    if destination.is_symlink():
        raise ValueError("output must not be a symlink")
    try:
        existing = destination.lstat()
    except FileNotFoundError:
        existing_mode = None
    else:
        if not stat.S_ISREG(existing.st_mode):
            raise ValueError("output must be a regular file")
        # Replacing a file should retain its ordinary access bits. Do not
        # carry setuid/setgid/sticky bits onto content written by this process.
        existing_mode = stat.S_IMODE(existing.st_mode) & 0o777
    temporary = None
    try:
        with NamedTemporaryFile(dir=destination.parent, prefix=".bisub-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
        if existing_mode is not None:
            os.chmod(temporary, existing_mode)
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
