# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""A fake ``python3`` whose ``-m build`` writes a minimal sdist and wheel."""

import shlex
from pathlib import Path

STUB_TEMPLATE = """#!/bin/sh
set -eu
staging="$(mktemp -d)"
mkdir -p "$staging/{root}" dist
for name in {members}; do
  : >"$staging/{root}/$name"
done
tar -czf "dist/{root}.tar.gz" -C "$staging" {root}
: >"dist/{root}-py3-none-any.whl"
rm -rf "$staging"
"""


def create_build_stub(directory: Path, root: str, members: list[str]) -> Path:
    """Write a ``python3`` that builds an sdist of the given root and return its folder.

    The sdist holds the listed files under its root directory, and the wheel is
    empty, so the release script can check them without a build backend.
    """
    directory.mkdir(parents=True, exist_ok=True)
    stub = directory / "python3"
    stub.write_text(
        STUB_TEMPLATE.format(
            root=shlex.quote(root),
            members=" ".join(shlex.quote(member) for member in members),
        ),
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return directory
