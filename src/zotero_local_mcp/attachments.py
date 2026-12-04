"""The attachment folder of an Obsidian vault, for figures cut from PDFs in a flat Sub-Sub folder.

Obsidian keeps it in <vault>/.obsidian/app.json, key attachmentFolderPath. "" , "/" and "./" mean
the vault root. "./sub" means sub/ next to the note; in a flat folder the notes are in the root, so
that is <vault>/sub. Any other value is a path from the vault root. Same rules as Sub-Sub
(attachmentFolder in src/flat.ts)."""

from __future__ import annotations

import json
import os
from pathlib import Path


def attachment_dir(vault: Path) -> Path:
    """The folder for new attachments. The vault root when app.json is missing or cannot be read, has
    no attachmentFolderPath, or names a folder outside the vault."""
    vault = Path(vault)
    try:
        value = json.loads((vault / ".obsidian" / "app.json").read_text(encoding="utf-8"))["attachmentFolderPath"]
    except (OSError, ValueError, KeyError, TypeError):
        return vault
    if not isinstance(value, str):
        return vault
    if value.startswith("./"):
        value = value[2:]
    value = value.strip("/")
    if not value:
        return vault
    folder = vault / value
    # The folder must be inside the vault ("../x" or "a/../../x" is not). The check is on the
    # normalised paths, so a folder that does not exist yet passes.
    root = os.path.normpath(os.path.abspath(vault))
    target = os.path.normpath(os.path.abspath(folder))
    if target == root or not target.startswith(root + os.sep):
        return vault
    return folder
