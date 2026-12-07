# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Systemd service unit rendering, installation and removal."""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Literal

ServiceMode = Literal["user", "system"]
USER_MODE: ServiceMode = "user"
SYSTEM_MODE: ServiceMode = "system"
UNIT_NAME = "bot-obormot.service"
CONFIG_ERROR_STATUS = 2
SYSTEM_UNIT_DIRECTORY = Path("/etc/systemd/system")

_NETWORK_DEPENDENCIES = "After=network-online.target\nWants=network-online.target\n"

_UNIT_TEMPLATE = """[Unit]
Description={description}
{dependencies}
[Service]
{directives}

[Install]
WantedBy={wanted_by}
"""


class UnitEnabledError(Exception):
    """The unit is still enabled, so removing its file would strand the service.

    systemd 253 to 256 cannot disable a unit whose file is gone, which leaves
    the service running and its link in the target's wants directory.
    """


def _escape_systemd_path(value: str) -> str:
    """Escape a path for WorkingDirectory=, which systemd reads verbatim."""
    if any(character in value for character in "\x00\r\n"):
        message = "Systemd paths must not contain null bytes or line breaks."
        raise ValueError(message)
    return value.replace("%", "%%")


def _quote_systemd_value(value: str) -> str:
    """Quote a systemd value and escape specifier characters."""
    if any(character in value for character in "\x00\r\n"):
        message = "Systemd values must not contain null bytes or line breaks."
        raise ValueError(message)
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    return f'"{escaped}"'


def _wanted_by(mode: ServiceMode) -> str:
    """Return the target that pulls the unit in once it is enabled."""
    return "multi-user.target" if mode == SYSTEM_MODE else "default.target"


def default_unit_directory(mode: ServiceMode) -> Path:
    """Return the directory that holds units for the selected mode."""
    if mode == SYSTEM_MODE:
        return SYSTEM_UNIT_DIRECTORY
    return Path.home() / ".config" / "systemd" / "user"


def installed_program(interpreter: Path) -> Path:
    """Return the executable bot-obormot installed next to the interpreter."""
    program = interpreter.parent / "bot-obormot"
    if not (program.is_file() and os.access(program, os.X_OK)):
        message = f"Program {program} is missing or not executable"
        raise FileNotFoundError(message)
    return program


def render_service_unit(home: Path, *, mode: ServiceMode, program: Path) -> str:
    """Render a systemd unit without filesystem or system side effects."""
    if not home.is_absolute():
        message = "The bot-obormot home directory must be an absolute path."
        raise ValueError(message)
    if not program.is_absolute():
        message = "The bot-obormot program must be an absolute path"
        raise ValueError(message)
    if mode not in {USER_MODE, SYSTEM_MODE}:
        message = f"Unsupported systemd service mode: {mode}"
        raise ValueError(message)

    directives = ["Type=simple"]
    if mode == SYSTEM_MODE:
        directives.extend(("User=bot-obormot", "Group=bot-obormot"))

    executable = _quote_systemd_value(str(program))
    directives.extend(
        (
            f"WorkingDirectory={_escape_systemd_path(str(home))}",
            f"Environment={_quote_systemd_value(f'BOT_OBORMOT_HOME={home}')}",
            "Environment=PYTHONUNBUFFERED=1",
            f"ExecStart={executable} run",
            "Restart=on-failure",
            "RestartSec=5",
            f"RestartPreventExitStatus={CONFIG_ERROR_STATUS}",
            "UMask=0077",
        )
    )
    if mode == SYSTEM_MODE:
        directives.extend(
            (
                "",
                "# Process and filesystem sandbox.",
                "NoNewPrivileges=true",
                "PrivateTmp=true",
                "ProtectSystem=strict",
                f"ReadWritePaths={_quote_systemd_value(str(home))}",
                "ProtectKernelTunables=true",
                "ProtectKernelModules=true",
                "ProtectControlGroups=true",
                "RestrictNamespaces=true",
                "LockPersonality=true",
            )
        )

    return _UNIT_TEMPLATE.format(
        description="bot-obormot Telegram bot",
        dependencies=_NETWORK_DEPENDENCIES if mode == SYSTEM_MODE else "",
        directives="\n".join(directives),
        wanted_by=_wanted_by(mode),
    )


def _publish_unit_file(
    descriptor: int,
    content: str,
    temporary_path: Path,
    paths: tuple[Path, Path],
    *,
    exists: bool,
) -> None:
    """Write the unit to its temporary file and move it into place."""
    unit_path, backup_path = paths
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    temporary_path.chmod(0o644)
    if exists:
        shutil.copy2(unit_path, backup_path)
        temporary_path.replace(unit_path)
    else:
        os.link(temporary_path, unit_path)


def install_service_unit(
    home: Path,
    *,
    mode: ServiceMode,
    program: Path,
    force: bool = False,
    unit_directory: Path | None = None,
) -> Path:
    """Install a unit without enabling or starting the service.

    An existing unit is never replaced without ``force``; with ``force`` the old
    file is saved as ``<unit>.bak``.
    """
    directory = unit_directory or default_unit_directory(mode)
    unit_path = directory / UNIT_NAME
    backup_path = unit_path.with_name(f"{UNIT_NAME}.bak")
    exists = unit_path.exists() or unit_path.is_symlink()
    if exists and not force:
        message = f"Systemd unit exists: {unit_path}; pass --force to replace it."
        raise FileExistsError(message)

    content = render_service_unit(home, mode=mode, program=program)
    directory.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{UNIT_NAME}.", dir=directory
    )
    temporary_path = Path(temporary_name)
    try:
        _publish_unit_file(
            descriptor,
            content,
            temporary_path,
            (unit_path, backup_path),
            exists=exists,
        )
    finally:
        temporary_path.unlink(missing_ok=True)
    return unit_path


def uninstall_service_unit(
    *,
    mode: ServiceMode,
    unit_directory: Path | None = None,
) -> Path | None:
    """Remove the unit file without stopping or disabling the service.

    Returns the removed path, or ``None`` when no unit was installed. An
    enabled unit is refused, since it must be disabled while its file exists.
    """
    directory = unit_directory or default_unit_directory(mode)
    unit_path = directory / UNIT_NAME
    if not (unit_path.exists() or unit_path.is_symlink()):
        return None
    link = directory / f"{_wanted_by(mode)}.wants" / UNIT_NAME
    if link.exists() or link.is_symlink():
        message = f"Systemd unit is enabled through {link}; disable it first."
        raise UnitEnabledError(message)
    unit_path.unlink()
    return unit_path
