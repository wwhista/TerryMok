import pytest

from terrymok.notes import NoteSearch


def test_retrieves_fix_after_typo_with_original_file_and_line(tmp_path):
    wifi = tmp_path / "wifi.md"
    wifi.write_text("Router reboot\n\nBluetooth headset crackles\nSwitch the microphone profile.", encoding="utf-8-sig")
    disk = tmp_path / "disk.txt"
    disk.write_text("Storage device full\nRemove unused disk images.", encoding="utf-8")
    index = NoteSearch([disk, wifi, wifi])
    hit = index.search("bluetooh hedset crackles")[0]
    assert (hit.path, hit.line) == (wifi, 3)
    assert "microphone profile" in hit.text
    assert len(index.passages) == 3
    assert index.search("яяяяяя") == []


def test_cyrillic_source_after_long_block(tmp_path):
    note = tmp_path / "ремонт.txt"
    note.write_text("первая строка\n" * 8 + "отвалился вайфай после сна", encoding="utf-8")
    assert NoteSearch([note]).search("вайфай после сна")[0].line == 9


def test_invalid_encoding_and_empty_file(tmp_path):
    note = tmp_path / "bad.txt"
    note.write_bytes(b"\xff")
    with pytest.raises(ValueError, match="UTF-8"):
        NoteSearch([note])
    note.write_text("  \n")
    with pytest.raises(ValueError, match="нет текста"):
        NoteSearch([note])

def test_exact_mode_matches_literal_punctuation_in_source_order(tmp_path, monkeypatch):
    from terrymok import notes

    note = tmp_path / "log.md"
    note.write_text("Error E.42\n\nError EX42\n\nAgain e.42", encoding="utf-8")
    monkeypatch.setattr(notes, "build_features", lambda *args: pytest.fail("Built fuzzy index"))
    index = NoteSearch([note])
    assert [p.line for p in index.search("e.42", exact=True)] == [1, 5]
    assert [p.line for p in index.search("e.42", limit=1, exact=True)] == [1]
    assert index.search("E.43", exact=True) == []


def test_switch_search_modes_on_same_files(tmp_path):
    note = tmp_path / "audio.txt"
    note.write_text("Bluetooth headset crackles.", encoding="utf-8")
    index = NoteSearch([note])
    for _ in range(2):
        assert index.search("bluetooh hedset", exact=True) == []
        assert index.search("bluetooh hedset")[0].path == note
