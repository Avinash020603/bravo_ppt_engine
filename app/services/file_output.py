"""Safe temporary-file handling for generated decks.

Each deck is written to a fresh private temporary directory (created with mkdtemp, which
uses owner-only permissions), returned to the caller, and the directory is removed once the
HTTP response has been sent. Nothing is kept on disk and no input payload is persisted."""

from __future__ import annotations

import logging
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.presentation.generator import build_presentation, suggested_filename
from app.schemas.request import PresentationRequest

log = logging.getLogger("bravo_ppt_engine.file_output")

PPTX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


@dataclass
class TempDeck:
    path: Path
    filename: str

    def cleanup(self) -> None:
        shutil.rmtree(self.path.parent, ignore_errors=True)
        log.debug("temporary deck directory removed")


def write_temp_deck(payload: PresentationRequest) -> TempDeck:
    tmp_dir = Path(tempfile.mkdtemp(prefix="bravo-ppt-"))
    filename = suggested_filename(payload)
    path = tmp_dir / filename
    try:
        build_presentation(payload).save(path)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise
    return TempDeck(path=path, filename=filename)


def write_deck(payload: PresentationRequest, out_path: Path) -> Path:
    """Write a deck to an explicit path (CLI / local use)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    build_presentation(payload).save(out_path)
    return out_path
