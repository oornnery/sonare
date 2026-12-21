"""Open a Sonare folder in the system file manager."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import open_path, toast

from sonare.i18n import t

if TYPE_CHECKING:
    from pathlib import Path


def open_folder(folder: Path) -> None:
    """Opens `folder`, creating it if it does not exist yet (the recordings one is only born at
    the first recording)."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        open_path(folder)
    except (OSError, ValueError) as exc:
        toast(t('Could not open the folder'), description=str(exc), tone='warning')
