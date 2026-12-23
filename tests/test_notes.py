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
