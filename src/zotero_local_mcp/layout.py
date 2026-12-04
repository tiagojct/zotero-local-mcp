"""The layout of the Sub-Sub folder (ZOTERO_VAULT), in one of three styles, read from the disk:

- title: TitleCase folders and names (Inbox/, "Zotero import queue.md").
- lower: lowercase folders and slugs (inbox/, zotero-import-queue.md).
- flat: no Sub-Sub subfolders. Everything is in the root of the folder. Working files and settings
  files start with subsub- (subsub-import-queue.md, subsub-tags.md, subsub-agent.md,
  subsub-alerts.md). Notes have plain lowercase names (the citekey, or YYYY-MM-DD-slug). Names have
  hyphens and no underscores. New notes get the front matter type, subsub (the kind) and date. A
  folder is flat when it holds subsub-agent.md or subsub-tags.md and no Sub-Sub subfolder, and it is
  not the home folder. Subfolders win over the marker files.

Same rules as Subsub (src/layout.ts). The name cases are in tests/fixtures/layout-names.json; Sub-Sub
keeps an exact copy in test/fixtures/layout-names.json."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path
from typing import Literal

Style = Literal["title", "lower", "flat"]

LOWER_DIRS = ("inbox", "literature", "syntheses", "research", "zotero")
TITLE_DIRS = tuple(d.capitalize() for d in LOWER_DIRS)
GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "κ": "kappa", "μ": "mu"}
SETTINGS_LOWER = {"tags": "zotero-tags.md", "rules": "zotero-agent.md", "alerts": "literature-alerts.md"}
SETTINGS_TITLE = {"tags": "Zotero tags.md", "rules": "Zotero agent.md", "alerts": "Literature alerts.md"}
SETTINGS_FLAT = {"tags": "subsub-tags.md", "rules": "subsub-agent.md", "alerts": "subsub-alerts.md"}
FLAT_MARKERS = (SETTINGS_FLAT["rules"], SETTINGS_FLAT["tags"])
# Folders whose notes are working files in a flat folder (subsub- names); the rest are notes.
WORK_DIRS = ("Inbox", "Zotero")
WORK_PREFIX = re.compile(r"(?:zotero|literature|sub-sub)\s+", re.I)  # matched at the start only
# A title that is already a flat name (subsub-tag-review-05) keeps one prefix; "subsub" alone is the prefix only.
FLAT_PREFIX = re.compile(r"subsub(?:-+|$)", re.I)  # matched at the start only
DATED = re.compile(r"(\d{4}-\d{2}-\d{2})(?:[\s_-]+(.+))?", re.S)


def _names(vault: Path) -> set[str]:
    """The exact names in the folder (os.listdir). On macOS, Path.exists finds Inbox/ for inbox/."""
    try:
        return set(os.listdir(vault))
    except OSError:
        return set()


def _is_home(vault: Path) -> bool:
    """True when the folder is the home folder. When a path cannot be resolved, the absolute paths are
    compared; when the home folder is not known, nothing is home."""
    try:
        home = Path.home()
    except RuntimeError:
        return False
    try:
        return Path(vault).resolve() == home.resolve()
    except (OSError, RuntimeError):
        return os.path.abspath(vault) == os.path.abspath(home)


def has_flat_marker(vault: Path) -> bool:
    """True when the folder holds subsub-agent.md or subsub-tags.md (exact name). It ignores subfolders
    and the home folder: it serves the warning for a folder that has both the marker and subfolders."""
    return bool(_names(vault).intersection(FLAT_MARKERS))


def layout_style(vault: Path) -> Style:
    """"lower" when the folder holds a subfolder with an exact lowercase name, "title" when it holds one
    with a TitleCase name (subfolders win). With no known subfolder: "flat" when it holds subsub-agent.md
    or subsub-tags.md and is not the home folder; else "lower" for a folder named sub-sub, and "title"
    for any other. The names come from os.listdir: on macOS, Path.exists finds Inbox/ for inbox/."""
    return _style(vault, _names(vault))


def _style(vault: Path, names: set[str]) -> Style:
    if names.intersection(LOWER_DIRS):
        return "lower"
    if names.intersection(TITLE_DIRS):
        return "title"
    if names.intersection(FLAT_MARKERS) and not _is_home(vault):
        return "flat"
    # No known subfolder: a folder named sub-sub (it can be new or empty) is the lower style.
    return "lower" if Path(vault).name == "sub-sub" else "title"


def dir_path(vault: Path, name: str) -> Path:
    """The path of a subfolder (given in TitleCase, e.g. "Inbox"). A folder that exists with the exact
    name, or with the lowercase name, is used as it is. Only when neither exists, the style decides.
    A flat folder has no subfolders: every name is the root."""
    names = _names(vault)
    style = _style(vault, names)
    if style == "flat":
        return vault
    if name in names:
        return vault / name
    if name.lower() in names:
        return vault / name.lower()
    return vault / (name.lower() if style == "lower" else name)


def _slug(text: str, limit: int, flat: bool = False) -> str:
    """A name slug. flat=True turns every _ into - after the NFKD step (it makes _ from the full-width
    and dashed low lines U+FF3F and U+FE4D), so a flat name has no underscore."""
    for g, w in GREEK.items():
        text = text.replace(g, w)
    text = re.sub("[ºª'’‘`]", "", text)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()
    if flat:
        text = text.replace("_", "-")
    lead = "_" if text.startswith("_") else ""
    text = re.sub(r"[^a-z0-9_]+", "-", text)
    text = re.sub(r"^[-_]+|[-_]+$", "", text)
    text = re.sub(r"-{2,}", "-", text)
    if len(text) > limit:
        cut = text.rfind("-", 0, limit + 1)
        text = re.sub(r"[-_]+$", "", text[:cut] if cut > 0 else text[:limit])
    return lead + text


def _flat_slug(text: str, limit: int) -> str:
    """The slug of a flat name: today's _slug, with _ also turned into - (before the slug is cut)."""
    return _slug(text, limit, flat=True)


def note_name(vault: Path, title: str) -> str:
    """The name (no extension) of a note this server writes. Title style: the title as it is. Lower
    style: a slug; a leading date YYYY-MM-DD becomes YYYY-MM-DD_slug. Flat style: a slug with hyphens
    only; a leading date becomes YYYY-MM-DD-slug."""
    style = layout_style(vault)
    if style == "title":
        return title
    sep = "-" if style == "flat" else "_"
    slug = _flat_slug if style == "flat" else _slug
    m = DATED.fullmatch(title)
    if m:
        rest = slug(m.group(2), 69) if m.group(2) else ""
        return f"{m.group(1)}{sep}{rest}" if rest else m.group(1)
    return slug(title, 80)


def work_name(vault: Path, title: str) -> str:
    """The name (no extension) of a working file (tag review, import queue, alerts, requests). Flat
    style: subsub-<date->?<slug>. One leading word Zotero, Literature or Sub-Sub is dropped from the
    title (after a leading date), because the subsub- prefix replaces it. A title that already starts
    with subsub- (any case) keeps one prefix; "subsub" or "subsub-" alone gives "subsub". Other
    styles: as note_name."""
    if layout_style(vault) != "flat":
        return note_name(vault, title)
    date = ""
    rest = title
    m = DATED.fullmatch(title)
    if m:
        date, rest = m.group(1), m.group(2) or ""
    flat = FLAT_PREFIX.match(rest)
    if flat:
        rest = rest[flat.end():]
    prefix = WORK_PREFIX.match(rest)
    if prefix:
        rest = rest[prefix.end():]
    slug = _flat_slug(rest, 69 if date else 80)
    return "-".join(p for p in ("subsub", date, slug) if p)


def note_path(vault: Path, folder: str, title: str, ext: str = ".md") -> Path:
    """The path of a note this server writes. folder is Inbox, Literature, Syntheses, Research or
    Zotero. Flat style: in the root; Inbox and Zotero hold working files (subsub- names), the others
    hold notes. Other styles: in the folder of the style, named by note_name."""
    if layout_style(vault) == "flat":
        name = work_name(vault, title) if folder in WORK_DIRS else note_name(vault, title)
        return vault / f"{name}{ext}"
    return dir_path(vault, folder) / f"{note_name(vault, title)}{ext}"


def settings_path(vault: Path, which: str) -> Path | None:
    """Default place of a settings file (tags, rules, alerts). Flat style: subsub-<name> in the root.
    Lower style: zotero/<name>. Title style: Systems/<name> for alerts (today's default); no default
    for the others."""
    style = layout_style(vault)
    if style == "flat":
        return vault / SETTINGS_FLAT[which]
    if style == "lower":
        return dir_path(vault, "Zotero") / SETTINGS_LOWER[which]
    if which == "alerts":
        return vault / "Systems" / SETTINGS_TITLE[which]
    return None


def flat_props(vault: Path, kind: str, today: str) -> str:
    """The front matter lines (without the --- lines) that a note gets in a flat folder: type, subsub
    (the kind) and date. Server notes are all working files, so the type is note. Other styles: none."""
    if layout_style(vault) != "flat":
        return ""
    return f"type: note\nsubsub: {kind}\ndate: {today}\n"
