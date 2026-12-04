from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from zotero_local_mcp.client import ZoteroError
from zotero_local_mcp.config import Settings
from zotero_local_mcp.layout import (
    dir_path, flat_props, has_flat_marker, layout_style, note_name, note_path, settings_path, work_name,
)
from zotero_local_mcp.review import expand


def lower_vault(tmp_path):
    for d in ("inbox", "literature", "zotero"):
        (tmp_path / d).mkdir()
    return tmp_path


def title_vault(tmp_path):
    for d in ("Inbox", "Literature", "Zotero"):
        (tmp_path / d).mkdir()
    return tmp_path


def test_style_lower(tmp_path):
    assert layout_style(lower_vault(tmp_path)) == "lower"
    assert dir_path(tmp_path, "Inbox") == tmp_path / "inbox"


def test_style_title_and_empty(tmp_path):
    assert layout_style(tmp_path / "missing") == "title"
    assert layout_style(tmp_path) == "title"
    assert layout_style(title_vault(tmp_path)) == "title"
    assert dir_path(tmp_path, "Inbox") == tmp_path / "Inbox"


def test_style_uses_exact_names_not_exists(tmp_path):
    # On a case-insensitive disk (APFS), (tmp/"inbox").exists() is true for Inbox/.
    title_vault(tmp_path)
    assert layout_style(tmp_path) == "title"


VECTORS = [
    ("A baleia branca simboliza o que não pode ser conhecido", "a-baleia-branca-simboliza-o-que-nao-pode-ser-conhecido"),
    ("α-Klotho", "alpha-klotho"),
    ("2026-10-19 AFLRSI | Avaliação", "2026-10-19_aflrsi-avaliacao"),
    ("1998-05-20 - O Enforcado", "1998-05-20_o-enforcado"),
    ("2026-08-20", "2026-08-20"),
    ("7ºCNFC - Interpretar a função respiratória na era da IA", "7cnfc-interpretar-a-funcao-respiratoria-na-era-da-ia"),
    ("ERS Learning Resources Director 2027–2030 — Interview Prep", "ers-learning-resources-director-2027-2030-interview-prep"),
    ("This Is a Rare Arena in Which People Think A.I. Is Helping. It’s Making Things Worse.",
     "this-is-a-rare-arena-in-which-people-think-a-i-is-helping-its-making-things"),
    ("qd-2026-05-06_workshop-sw-2ed", "qd-2026-05-06_workshop-sw-2ed"),
    ("_starbuck", "_starbuck"),
    ("Pasted image 20260831155638", "pasted-image-20260831155638"),
    ("Reuniões", "reunioes"),
    ("Reuniões", "reunioes"),
]


@pytest.mark.parametrize("title,expected", VECTORS)
def test_note_name_vectors(tmp_path, title, expected):
    assert note_name(lower_vault(tmp_path), title) == expected


def test_title_style_unchanged(tmp_path):
    title_vault(tmp_path)
    assert note_name(tmp_path, "Zotero import queue") == "Zotero import queue"
    assert Settings(vault=tmp_path).queue_path == tmp_path / "Inbox" / "Zotero import queue.md"


def test_import_queue_lower(tmp_path):
    lower_vault(tmp_path)
    assert Settings(vault=tmp_path).queue_path == tmp_path / "inbox" / "zotero-import-queue.md"


def test_settings_defaults_lower(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOTERO_MCP_ENV", str(tmp_path / "none"))
    for k in ("ZOTERO_VOCAB", "ZOTERO_ALERTS"):
        monkeypatch.delenv(k, raising=False)
    vault = lower_vault(tmp_path)
    monkeypatch.setenv("ZOTERO_VAULT", str(vault))
    s = Settings.from_env()
    assert s.alerts_config == vault / "zotero" / "literature-alerts.md"
    assert s.vocab_path == vault / "zotero" / "zotero-tags.md"
    monkeypatch.setenv("ZOTERO_ALERTS", str(tmp_path / "mine.md"))
    monkeypatch.setenv("ZOTERO_VOCAB", str(tmp_path / "v.md"))
    s = Settings.from_env()
    assert s.alerts_config == tmp_path / "mine.md"
    assert s.vocab_path == tmp_path / "v.md"


def test_settings_defaults_title(tmp_path, monkeypatch):
    monkeypatch.setenv("ZOTERO_MCP_ENV", str(tmp_path / "none"))
    for k in ("ZOTERO_VOCAB", "ZOTERO_ALERTS"):
        monkeypatch.delenv(k, raising=False)
    vault = title_vault(tmp_path)
    monkeypatch.setenv("ZOTERO_VAULT", str(vault))
    s = Settings.from_env()
    assert s.alerts_config == vault / "Systems" / "Literature alerts.md"
    assert s.vocab_path is None


def test_alert_note_name_lower(tmp_path):
    lower_vault(tmp_path)
    name = note_name(tmp_path, f"Literature alerts {dt.date(2026, 11, 3).isoformat()}")
    assert tmp_path / "inbox" / f"{name}.md" == tmp_path / "inbox" / "literature-alerts-2026-11-03.md"
    assert note_name(tmp_path, "Literature alerts") == "literature-alerts"


def test_tag_review_lower(tmp_path):
    lower_vault(tmp_path)
    assert note_name(tmp_path, "Zotero tag review 32") + ".md" == "zotero-tag-review-32.md"


def test_review_finds_lower_note(tmp_path):
    lower_vault(tmp_path)
    note = tmp_path / "inbox" / "zotero-tag-review-32.md"
    note.write_text("x", encoding="utf-8")
    notes, missing = expand(["32"], tmp_path)
    assert notes == [note] and missing == []


def test_review_finds_title_note(tmp_path):
    title_vault(tmp_path)
    note = tmp_path / "Inbox" / "Zotero tag review 32.md"
    note.write_text("x", encoding="utf-8")
    notes, missing = expand(["32"], tmp_path)
    assert notes == [note] and missing == []


async def test_write_tag_review_lower(lib, tmp_path):
    vault = tmp_path / "vault"
    (vault / "inbox").mkdir(parents=True)
    lib.s = type(lib.s)(**{**lib.s.__dict__, "vault": vault})
    res = await lib.write_tag_review("Zotero tag review 41", [{"key": "AAAA1111", "tags": ["topic/spirometry"]}])
    assert res["path"] == "inbox/zotero-tag-review-41.md"
    assert (vault / "inbox" / "zotero-tag-review-41.md").exists()


async def test_write_tag_review_with_folder_follows_layout(lib, tmp_path):
    vault = tmp_path / "vault"
    (vault / "inbox").mkdir(parents=True)
    lib.s = type(lib.s)(**{**lib.s.__dict__, "vault": vault})
    res = await lib.write_tag_review("Inbox/Zotero tag review 45", [{"key": "AAAA1111", "tags": ["topic/spirometry"]}])
    assert res["path"] == "inbox/zotero-tag-review-45.md"
    assert not (vault / "inbox" / "Zotero tag review 45.md").exists()


async def test_write_tag_review_with_folder_title_style(lib, tmp_path):
    vault = tmp_path / "vault"
    (vault / "Inbox").mkdir(parents=True)
    lib.s = type(lib.s)(**{**lib.s.__dict__, "vault": vault})
    res = await lib.write_tag_review("Inbox/Zotero tag review 45", [{"key": "AAAA1111", "tags": ["topic/spirometry"]}])
    assert res["path"] == "Inbox/Zotero tag review 45.md"


def test_dir_path_follows_exact_folder(tmp_path):
    (tmp_path / "Inbox").mkdir()
    (tmp_path / "research").mkdir()
    assert dir_path(tmp_path, "Inbox") == tmp_path / "Inbox"
    assert dir_path(tmp_path, "Research") == tmp_path / "research"
    assert dir_path(tmp_path, "Syntheses") == tmp_path / "syntheses"  # neither exists: the style


async def test_bakeoff_reference_links(lib, tmp_path):
    from zotero_local_mcp.bakeoff import Bakeoff
    for style, inbox, ref, link in (("title", "Inbox", "Model test reference.md", "[[Zotero tags]]"),
                                    ("lower", "inbox", "model-test-reference.md", "[[zotero-tags]]")):
        vault = tmp_path / style
        (vault / inbox).mkdir(parents=True)
        lib.s = type(lib.s)(**{**lib.s.__dict__, "vault": vault, "state_dir": tmp_path / f"st-{style}"})
        await Bakeoff(lib).make_sample(n=2)
        text = (vault / inbox / ref).read_text(encoding="utf-8")
        assert link in text and "{tags_link}" not in text


def test_empty_folder_named_sub_sub_is_lower(tmp_path):
    root = tmp_path / "sub-sub"
    root.mkdir()
    assert layout_style(root) == "lower"
    assert dir_path(root, "Inbox") == root / "inbox"
    # A folder that does not exist yet.
    assert layout_style(tmp_path / "new" / "sub-sub") == "lower"
    assert layout_style(tmp_path / "other") == "title"


def test_sub_sub_with_titlecase_subfolder_is_title(tmp_path):
    root = tmp_path / "sub-sub"
    root.mkdir()
    (root / "Inbox").mkdir()
    assert layout_style(root) == "title"


def test_settings_path_uses_existing_zotero_folder(tmp_path):
    from zotero_local_mcp.layout import settings_path
    (tmp_path / "inbox").mkdir()
    (tmp_path / "zotero").mkdir()
    assert settings_path(tmp_path, "tags") == tmp_path / "zotero" / "zotero-tags.md"
    root = tmp_path / "sub-sub"
    root.mkdir()
    (root / "Zotero").mkdir()  # TitleCase folder: title style, no default for tags
    assert settings_path(root, "tags") is None


def test_settings_path_follows_mixed_zotero_name(tmp_path):
    from zotero_local_mcp.layout import settings_path
    (tmp_path / "inbox").mkdir()
    (tmp_path / "Zotero").mkdir()
    assert settings_path(tmp_path, "tags") == tmp_path / "Zotero" / "zotero-tags.md"


NAME_CASES = json.loads((Path(__file__).parent / "fixtures" / "layout-names.json").read_text(encoding="utf-8"))


def flat_vault(tmp_path):
    (tmp_path / "subsub-agent.md").write_text("x", encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("row", NAME_CASES, ids=lambda r: f"{r['style']}-{r['fn']}-{r['title'][:40]}")
def test_names_fixture(tmp_path, row):
    # The same file is read by Sub-Sub (test/fixtures/layout-names.json): both must give these names.
    vault = {"flat": flat_vault, "lower": lower_vault, "title": title_vault}[row["style"]](tmp_path)
    assert layout_style(vault) == row["style"]
    fn = {"note": note_name, "work": work_name}[row["fn"]]
    assert fn(vault, row["title"]) == row["expected"]


def test_flat_detection(tmp_path):
    only_tags = tmp_path / "a"
    only_tags.mkdir()
    (only_tags / "subsub-tags.md").write_text("x", encoding="utf-8")
    assert layout_style(only_tags) == "flat"
    assert has_flat_marker(only_tags)

    mixed = tmp_path / "b"
    (mixed / "Inbox").mkdir(parents=True)
    (mixed / "subsub-agent.md").write_text("x", encoding="utf-8")
    assert layout_style(mixed) == "title"  # folders win
    assert has_flat_marker(mixed)

    mixed_lower = tmp_path / "c"
    (mixed_lower / "inbox").mkdir(parents=True)
    (mixed_lower / "subsub-tags.md").write_text("x", encoding="utf-8")
    assert layout_style(mixed_lower) == "lower"
    assert has_flat_marker(mixed_lower)

    empty = tmp_path / "d"
    empty.mkdir()
    assert layout_style(empty) == "title"
    assert not has_flat_marker(empty)
    assert not has_flat_marker(tmp_path / "missing")

    # The exact name decides: on a case-insensitive disk Path.exists finds subsub-agent.md for this one.
    caps = tmp_path / "e"
    caps.mkdir()
    (caps / "SUBSUB-AGENT.md").write_text("x", encoding="utf-8")
    assert layout_style(caps) == "title"
    assert not has_flat_marker(caps)


def test_flat_folder_named_sub_sub_stays_flat(tmp_path):
    root = tmp_path / "sub-sub"
    root.mkdir()
    (root / "subsub-tags.md").write_text("x", encoding="utf-8")
    assert layout_style(root) == "flat"


def test_home_is_never_flat(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    (tmp_path / "subsub-agent.md").write_text("x", encoding="utf-8")
    assert layout_style(tmp_path) == "title"
    assert has_flat_marker(tmp_path)  # the marker is there; layout_style is what rules out home
    # A symlink to home is home too.
    link = tmp_path.parent / (tmp_path.name + "-link")
    link.symlink_to(tmp_path)
    assert layout_style(link) == "title"


def test_home_check_survives_resolve_errors(tmp_path, monkeypatch):
    other = tmp_path / "other"
    other.mkdir()
    flat_vault(other)

    def broken(self, *a, **k):
        raise RuntimeError("Symlink loop")

    # resolve fails: the check falls back to the absolute paths, and the folder is not home.
    monkeypatch.setattr(Path, "resolve", broken)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert layout_style(other) == "flat"
    (tmp_path / "subsub-agent.md").write_text("x", encoding="utf-8")
    assert layout_style(tmp_path) == "title"

    # The home folder is not known: nothing to compare with.
    def no_home():
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.setattr(Path, "home", no_home)
    assert layout_style(other) == "flat"


def test_flat_paths(tmp_path):
    flat = tmp_path / "flat"
    flat.mkdir()
    v = flat_vault(flat)
    assert layout_style(v) == "flat"
    assert note_path(v, "Inbox", "Zotero import queue") == v / "subsub-import-queue.md"
    assert note_path(v, "Zotero", "Zotero tags") == v / "subsub-tags.md"
    assert note_path(v, "Research", "2026-12-04 Review") == v / "2026-12-04-review.md"
    assert note_path(v, "Literature", "smith2021") == v / "smith2021.md"
    assert note_path(v, "Syntheses", "Spirometry in COPD") == v / "spirometry-in-copd.md"
    assert note_path(v, "Inbox", "Copy request x", ext=".ris") == v / "subsub-copy-request-x.ris"
    for name in ("Inbox", "Literature", "Syntheses", "Research", "Zotero", "Systems"):
        assert dir_path(v, name) == v
    assert settings_path(v, "tags") == v / "subsub-tags.md"
    assert settings_path(v, "rules") == v / "subsub-agent.md"
    assert settings_path(v, "alerts") == v / "subsub-alerts.md"
    assert flat_props(v, "tag-review", "2026-12-04") == "type: note\nsubsub: tag-review\ndate: 2026-12-04\n"

    low = tmp_path / "low"
    low.mkdir()
    lo = lower_vault(low)
    assert flat_props(lo, "tag-review", "2026-12-04") == ""
    assert note_path(lo, "Inbox", "Zotero import queue") == lo / "inbox" / "zotero-import-queue.md"
    assert note_path(lo, "Research", "2026-12-04 Review") == lo / "research" / "2026-12-04_review.md"
    assert settings_path(lo, "tags") == lo / "zotero" / "zotero-tags.md"

    tit = tmp_path / "tit"
    tit.mkdir()
    ti = title_vault(tit)
    assert flat_props(ti, "tag-review", "2026-12-04") == ""
    assert note_path(ti, "Inbox", "Zotero import queue") == ti / "Inbox" / "Zotero import queue.md"
    assert note_path(ti, "Zotero", "Zotero tags", ext=".txt") == ti / "Zotero" / "Zotero tags.txt"
    assert settings_path(ti, "tags") is None


# ---------------------------------------------------------------- server callers in a flat folder

def test_flat_queue_and_review_paths(tmp_path):
    v = flat_vault(tmp_path)
    assert Settings(vault=v).queue_path == v / "subsub-import-queue.md"
    note = v / "subsub-tag-review-03.md"
    note.write_text("x", encoding="utf-8")
    notes, missing = expand(["3"], v)
    assert notes == [note] and missing == []
    notes, missing = expand(["4"], v)
    assert notes == [] and missing == ["subsub-tag-review-04.md"]


def front_matter(text: str) -> list[str]:
    assert text.startswith("---\n")
    return text[4:text.index("\n---\n", 4)].splitlines()


async def test_flat_tag_review_note(lib, tmp_path):
    today = dt.date.today().isoformat()
    rows = [{"key": "AAAA1111", "tags": ["topic/spirometry"]}]
    (tmp_path / "flat").mkdir()
    v = flat_vault(tmp_path / "flat")
    lib.s = type(lib.s)(**{**lib.s.__dict__, "vault": v})
    res = await lib.write_tag_review("Zotero tag review 03", rows)
    assert res["path"] == "subsub-tag-review-03.md"
    fm = front_matter((v / "subsub-tag-review-03.md").read_text(encoding="utf-8"))
    assert fm[0] == f"created: {today}"
    assert {"type: note", "subsub: tag-review", f"date: {today}"} <= set(fm)
    # A path with folders keeps only the file name: a flat folder has no subfolders.
    res = await lib.write_tag_review("Inbox/Zotero tag review 04", rows)
    assert res["path"] == "subsub-tag-review-04.md" and not (v / "Inbox").exists()
    # A name that already has the flat prefix does not get it twice.
    res = await lib.write_tag_review("subsub-tag-review-05.md", rows)
    assert res["path"] == "subsub-tag-review-05.md"
    # Notes are never overwritten.
    with pytest.raises(Exception, match="already exists"):
        await lib.write_tag_review("Zotero tag review 03", rows)
    # An absolute path into a subfolder of a flat vault keeps only the file name: Sub-Sub never
    # writes into the user's subfolders.
    (v / "Projects").mkdir()
    res = await lib.write_tag_review(str(v / "Projects" / "Review six.md"), rows)
    assert res["path"] == "subsub-review-six.md" and list((v / "Projects").iterdir()) == []
    # A name that is only the prefix has no name left.
    for empty in ("subsub", "subsub-", "SubSub-.md"):
        with pytest.raises(ZoteroError, match="no name"):
            await lib.write_tag_review(empty, rows)
    assert not (v / "subsub.md").exists()

    (tmp_path / "title").mkdir()
    t = title_vault(tmp_path / "title")
    lib.s = type(lib.s)(**{**lib.s.__dict__, "vault": t})
    res = await lib.write_tag_review("Zotero tag review 03", rows)
    assert res["path"] == "Inbox/Zotero tag review 03.md"
    text = (t / "Inbox" / "Zotero tag review 03.md").read_text(encoding="utf-8")
    assert "subsub:" not in text and "type:" not in text and f"created: {today}" in text


async def test_flat_alerts_note(fake, lib, tmp_path):
    from dataclasses import replace

    from fake_external import FakeExternal
    from zotero_local_mcp import alerts
    from zotero_local_mcp.external import External
    from zotero_local_mcp.library import Library
    from zotero_local_mcp.scholar import ReadOnlyZotero

    v = tmp_path / "flat"
    v.mkdir()
    flat_vault(v)
    (v / "subsub-alerts.md").write_text("---\ndays: 7\n---\n## PubMed\n\n- `FeNO` FeNO in asthma\n", encoding="utf-8")
    s = lib.s
    settings = Settings(api_url=s.api_url, vocab_path=s.vocab_path, marker=s.marker, state_dir=tmp_path / "st1",
                        auth_timeout=5, email="test@example.org", vault=v, alerts_config=v / "subsub-alerts.md")
    ext = External(email="test@example.org", transport=FakeExternal().transport())
    ro = Library(settings, ReadOnlyZotero(settings.api_url, settings.state_dir, 5, transport=fake.transport()))
    day = dt.date(2026, 9, 28)
    res = await alerts.run(settings, today=day, ext=ext, lib=ro)
    note = v / "subsub-alerts-2026-09-28.md"
    assert res["note"] == str(note)
    text = note.read_text(encoding="utf-8")
    fm = front_matter(text)
    assert fm[0] == "created: 2026-09-28"
    assert {"type: note", "subsub: alerts", "date: 2026-09-28"} <= set(fm)
    assert "[[subsub-alerts]]" in text and "from subsub-alerts-2026-09-28.md" in text
    # A second run the same day (fresh state, so the works are new again) gets a numbered name.
    res2 = await alerts.run(replace(settings, state_dir=tmp_path / "st2"), today=day, ext=ext, lib=ro)
    assert res2["note"] == str(v / "subsub-alerts-2026-09-28-2.md")
    assert "subsub: alerts" in (v / "subsub-alerts-2026-09-28-2.md").read_text(encoding="utf-8")


async def test_flat_import_queue_header(fake, lib, tmp_path):
    from fake_external import FakeExternal
    from zotero_local_mcp.external import External
    from zotero_local_mcp.library import Library
    from zotero_local_mcp.scholar import NoteOnlyZotero, Scholar

    today = dt.date.today().isoformat()
    for style in ("flat", "title"):
        v = tmp_path / style
        v.mkdir()
        flat_vault(v) if style == "flat" else title_vault(v)
        s = lib.s
        settings = Settings(api_url=s.api_url, vocab_path=s.vocab_path, marker=s.marker,
                            state_dir=tmp_path / f"st-{style}", auth_timeout=5, email="test@example.org", vault=v)
        ext = External(email="test@example.org", transport=FakeExternal().transport())
        ro = NoteOnlyZotero(settings.api_url, settings.state_dir, 5, transport=fake.transport())
        sch = Scholar(settings, ext, Library(settings, ro))
        res = await sch.queue_imports([{"identifier": "pmid:39000002", "label": "x"}])
        assert res["added"] == ["pmid:39000002"]
        text = settings.queue_path.read_text(encoding="utf-8")
        if style == "flat":
            assert settings.queue_path == v / "subsub-import-queue.md"
            assert front_matter(text) == ["type: note", "subsub: import-queue", f"date: {today}"]
            assert "Import queue for the Zotero librarian." in text and "- [ ] pmid:39000002" in text
            # A second call adds lines; the front matter stays as it is.
            await sch.queue_imports([{"identifier": "pmid:39000001"}])
            assert settings.queue_path.read_text(encoding="utf-8").count("subsub: import-queue") == 1
        else:
            assert settings.queue_path == v / "Inbox" / "Zotero import queue.md"
            assert text.startswith("Import queue for the Zotero librarian.")


async def test_flat_bakeoff_notes(lib, tmp_path):
    from zotero_local_mcp import bakeoff as bk
    v = tmp_path / "flat"
    v.mkdir()
    flat_vault(v)
    lib.s = type(lib.s)(**{**lib.s.__dict__, "vault": v, "state_dir": tmp_path / "st"})
    b = bk.Bakeoff(lib)
    res = await b.make_sample(n=2)
    ref = v / "subsub-model-test-reference.md"
    assert res["reference_note"] == str(ref)
    text = ref.read_text(encoding="utf-8")
    assert "[[subsub-tags]]" in text
    assert {"type: note", "subsub: model-test", f"date: {dt.date.today().isoformat()}"} <= set(front_matter(text))
    keys = list(bk.parse_reference(text))
    ref.write_text("\n".join(ln.rstrip().rstrip("|").rstrip() + " topic/asthma |" if ln.startswith(f"| {keys[0]} |")
                             else ln for ln in text.splitlines()), encoding="utf-8")
    b.submit("opencode-go/model-a", [{"key": keys[0], "tags": ["topic/asthma"]}])
    out = b.score()
    assert out["note"] == str(v / "subsub-model-test-results.md")
    results = (v / "subsub-model-test-results.md").read_text(encoding="utf-8")
    assert "[[subsub-model-test-reference]]" in results and "subsub: model-test" in results


@pytest.mark.parametrize("value, expected", [
    (None, ""),            # no app.json
    ("bad json", ""),      # unreadable
    ({}, ""),              # no attachmentFolderPath
    ({"attachmentFolderPath": ""}, ""),
    ({"attachmentFolderPath": "/"}, ""),
    ({"attachmentFolderPath": "./"}, ""),
    ({"attachmentFolderPath": "./assets"}, "assets"),  # next to the note, and notes are in the root
    ({"attachmentFolderPath": "Attachments"}, "Attachments"),
    ({"attachmentFolderPath": "/Files/img/"}, "Files/img"),
    ({"attachmentFolderPath": "../outside"}, ""),
    ({"attachmentFolderPath": "a/../../outside"}, ""),
    ({"attachmentFolderPath": 3}, ""),
])
def test_attachment_dir(tmp_path, value, expected):
    from zotero_local_mcp.attachments import attachment_dir
    v = tmp_path / "vault"
    v.mkdir()
    if value is not None:
        (v / ".obsidian").mkdir()
        raw = value if isinstance(value, str) else json.dumps(value)
        (v / ".obsidian" / "app.json").write_text(raw, encoding="utf-8")
    assert attachment_dir(v) == (v / expected if expected else v)
