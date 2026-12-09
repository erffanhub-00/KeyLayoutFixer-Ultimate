"""Tests for history storage: round-trip, search, export, corruption."""

import json

from keylayoutfixer.history import History


def test_add_and_list_round_trip(tmp_path):
    history = History(path=tmp_path / "history.json")
    history.add("sghl", "سلام", "enToFa")
    history.add("سلام", "sghl", "faToEn")
    # File order is chronological; list() is newest first.
    assert [item["original"] for item in history.list()] == ["سلام", "sghl"]
    stored = json.loads((tmp_path / "history.json").read_text(encoding="utf-8"))
    assert stored[0]["original"] == "sghl"
    assert stored[0]["dir"] == "enToFa"
    # Reloading from disk gives the same entries.
    reloaded = History(path=tmp_path / "history.json")
    assert len(reloaded.items) == 2
    assert reloaded.items[1]["converted"] == "sghl"


def test_history_survives_special_characters(tmp_path):
    # Braces, quotes, backslashes and "},{" inside converted text must
    # survive a save/load cycle (the old hand-rolled parser lost them).
    nasty = 'a{b}c "quoted" C:\\new\\test }{, x'
    history = History(path=tmp_path / "history.json")
    history.add(nasty, nasty, "enToFa")
    reloaded = History(path=tmp_path / "history.json")
    assert reloaded.items[0]["original"] == nasty
    assert reloaded.items[0]["converted"] == nasty


def test_max_items_cap(tmp_path):
    history = History(path=tmp_path / "history.json", max_items=3)
    for index in range(5):
        history.add(f"text{index}", f"converted{index}", "enToFa")
    assert [item["original"] for item in history.items] == [
        "text2",
        "text3",
        "text4",
    ]


def test_search(tmp_path):
    history = History(path=tmp_path / "history.json")
    history.add("sghl", "سلام", "enToFa")
    history.add("hello", "اثممخ", "enToFa")
    assert [item["original"] for item in history.search("سلام")] == ["sghl"]
    assert [item["original"] for item in history.search("HELLO")] == ["hello"]
    assert len(history.search("")) == 2


def test_export_csv(tmp_path):
    history = History(path=tmp_path / "history.json")
    history.add("a,b", "x\ny", "enToFa")
    out = tmp_path / "out.csv"
    history.export_csv(out)
    content = out.read_text(encoding="utf-8-sig")
    assert "Index,Time,Original,Converted,Direction" in content
    assert "English to Persian" in content
    # csv module quotes the comma/newline fields instead of breaking rows.
    assert content.count("English to Persian") == 1


def test_corrupt_file_is_backed_up_not_lost(tmp_path):
    path = tmp_path / "history.json"
    path.write_text("{not json at all", encoding="utf-8")
    history = History(path=path)
    assert history.items == []
    assert (tmp_path / "history.json.corrupt").exists()
    # And the history still works afterwards.
    history.add("sghl", "سلام", "enToFa")
    assert len(History(path=path).items) == 1


def test_clear(tmp_path):
    history = History(path=tmp_path / "history.json")
    history.add("sghl", "سلام", "enToFa")
    history.clear()
    assert history.items == []
    assert History(path=tmp_path / "history.json").items == []


def test_empty_original_is_not_recorded(tmp_path):
    history = History(path=tmp_path / "history.json")
    assert history.add("", "", "enToFa") is None
    assert history.items == []


def test_max_items_zero_records_nothing(tmp_path):
    path = tmp_path / "history.json"
    history = History(path=path, max_items=0)
    assert history.add("sghl", "سلام", "enToFa") is None
    assert history.items == []
    assert not path.exists()


def test_max_items_zero_loads_empty(tmp_path):
    path = tmp_path / "history.json"
    History(path=path, max_items=10).add("sghl", "سلام", "enToFa")
    assert History(path=path, max_items=0).items == []


def test_max_items_clamped(tmp_path):
    assert History(path=tmp_path / "h.json", max_items=999999).max_items == 1000
    assert History(path=tmp_path / "h.json", max_items=-1).max_items == 0
    assert History(path=tmp_path / "h.json", max_items="5").max_items == 200
    assert History(path=tmp_path / "h.json", max_items=True).max_items == 200


def test_history_file_private_permissions(tmp_path):
    import os
    import stat

    if os.name != "posix":
        import pytest

        pytest.skip("POSIX modes only")
    path = tmp_path / "data" / "history.json"
    History(path=path).add("sghl", "سلام", "enToFa")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_export_csv_neutralizes_formula_injection(tmp_path):
    history = History(path=tmp_path / "history.json")
    for payload in ("=2+5", "+2+5", "-2+5", "@SUM(1)", "\t=2+5", "  =2+5", "\r=2+5"):
        history.add(payload, payload, "enToFa")
    history.add("normal", "سلام", "enToFa")
    out = tmp_path / "out.csv"
    history.export_csv(out)
    content = out.read_text(encoding="utf-8-sig")
    for payload in ("=2+5", "+2+5", "-2+5", "@SUM(1)"):
        assert f"'{payload}" in content
    assert "'\t=2+5" in content or '"\'\t=2+5"' in content
    assert "'  =2+5" in content
    # Normal values are unchanged (no quote prefix).
    assert ",normal," in content


def test_oversized_history_file_is_backed_up(tmp_path):
    from keylayoutfixer.history import MAX_HISTORY_BYTES

    path = tmp_path / "history.json"
    path.write_bytes(b"[" + b" " * MAX_HISTORY_BYTES + b"]")
    history = History(path=path)
    assert history.items == []
    assert (tmp_path / "history.json.corrupt").exists()


def test_entry_text_is_capped(tmp_path):
    from keylayoutfixer.history import MAX_ENTRY_CHARS

    history = History(path=tmp_path / "history.json")
    entry = history.add("a" * (MAX_ENTRY_CHARS + 500), "b" * 5000, "enToFa")
    assert len(entry["original"]) == MAX_ENTRY_CHARS
    assert len(entry["converted"]) == MAX_ENTRY_CHARS


def test_export_does_not_follow_symlink(tmp_path):
    import os

    if os.name != "posix":
        import pytest

        pytest.skip("symlinks need POSIX here")
    history = History(path=tmp_path / "history.json")
    history.add("sghl", "سلام", "enToFa")
    victim = tmp_path / "victim.txt"
    victim.write_text("do not overwrite", encoding="utf-8")
    out = tmp_path / "out.csv"
    out.symlink_to(victim)
    history.export_csv(out)
    assert victim.read_text(encoding="utf-8") == "do not overwrite"
    assert not out.is_symlink()
    assert "سلام" in out.read_text(encoding="utf-8-sig")
