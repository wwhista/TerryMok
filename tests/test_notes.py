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


def test_all_words_requires_every_literal_term_in_one_passage(tmp_path):
    note = tmp_path / "repairs.txt"
    note.write_text("E.42\n\nUSB\n\nUSB-C\nОшибка E.42\n\nE-42 USB\n\ne.42 via usb",
                    encoding="utf-8")
    index = NoteSearch([note])
    query = "  .42\tUsB "
    assert [p.line for p in index.search(query, all_words=True)] == [5, 10]
    assert [p.line for p in index.search(query, limit=1, all_words=True)] == [5]
    assert index.search("E.43 USB", all_words=True) == []
    assert index.features is None


def test_cli_accepts_all_words_and_rejects_mixed_modes(tmp_path, monkeypatch, capsys):
    from terrymok import notes

    note = tmp_path / "work.md"
    note.write_text("Module unplugged from USB.", encoding="utf-8")
    args = ["notes", "--query", "USB module", "--all-words", str(note)]
    monkeypatch.setattr("sys.argv", args)
    notes.main()
    assert "Module unplugged from USB." in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", args + ["--exact"])
    with pytest.raises(SystemExit) as exc:
        notes.main()
    assert exc.value.code == 2


@pytest.mark.parametrize(("query", "exact", "all_words", "line"), [
    ("strasse", True, False, 4), ("USB E.42", False, True, 5),
    ("unplug adapter", False, False, 3),
])
def test_open_result_on_correct_source_line(tmp_path, query, exact, all_words, line):
    from terrymok.notes import result_offset, source_view

    note = tmp_path / "ремонт USB.md"
    original = "# Work\r\n\r\nUnplug adapter.\r\nStraße\r\nError E.42\r\nReconnect USB."
    note.write_bytes(original.encode("utf-8-sig"))
    hit = NoteSearch([note]).search(query, exact=exact, all_words=all_words)[0]
    offset = result_offset(hit, query, exact=exact, all_words=all_words)
    content, target = source_view(hit, offset)
    assert target == line
    assert content.splitlines() == original.splitlines()
    note.write_bytes(("new line\r\n" + original).encode("utf-8-sig"))
    assert source_view(hit, offset)[1] == line + 1


def test_obsolete_results_cannot_open_an_unrelated_line(tmp_path):
    from terrymok.notes import source_view

    note = tmp_path / "fix.txt"
    note.write_text("Restart router.")
    hit = NoteSearch([note]).search("router", exact=True)[0]
    for replacement in ["Different note.", "Changed.\nRestart router.\nRestart router."]:
        note.write_text(replacement)
        with pytest.raises(ValueError, match="Заметка изменилась"):
            source_view(hit, 0)
    note.unlink()
    with pytest.raises(FileNotFoundError):
        source_view(hit, 0)


def test_cli_open_missing_result_exits_before_launching_viewer(tmp_path, monkeypatch, capsys):
    from terrymok import notes

    note = tmp_path / "usb.md"
    note.write_text("Reconnect USB.")
    monkeypatch.setattr("sys.argv", ["notes", "--query", "USB", "--open-result", "2", str(note)])
    with pytest.raises(SystemExit) as exc:
        notes.main()
    assert exc.value.code == 1
    assert "Нет результата с номером 2" in capsys.readouterr().err


def test_refresh_selected_notes_repeats_query_and_recovers_after_failure(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import filedialog, messagebox, ttk
    from terrymok.notes import window

    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Tk desktop unavailable: {error}")
    root.withdraw()
    note = tmp_path / "repairs.txt"
    other = tmp_path / "extra.md"
    note.write_text("Old cable USB")
    other.write_text("")
    choices = iter([(note, other)])
    errors = []
    monkeypatch.setattr(tk, "Tk", lambda: root)
    monkeypatch.setattr(filedialog, "askopenfilenames", lambda **kwargs: next(choices))
    monkeypatch.setattr(messagebox, "showerror", lambda title, message, **kwargs: errors.append(message))

    def widgets(parent):
        for child in parent.winfo_children():
            yield child
            yield from widgets(child)

    def check():
        controls = list(widgets(root))
        buttons = {w.cget("text"): w for w in controls if isinstance(w, ttk.Button)}
        entry = next(w for w in controls if isinstance(w, ttk.Entry))
        output = next(w for w in controls if isinstance(w, tk.Text))
        refresh = buttons["Обновить заметки"]
        assert refresh.instate(["disabled"])
        buttons["Выбрать файлы"].invoke()
        entry.insert(0, "usb")
        buttons["Найти запись"].invoke()
        assert "Old cable USB" in output.get("1.0", "end")
        note.write_text("Retired cable")
        other.unlink()
        refresh.invoke()
        assert errors and "Old cable USB" in output.get("1.0", "end")
        buttons["Найти запись"].invoke()
        assert "Old cable USB" in output.get("1.0", "end")
        other.write_text("No match here\n\nReplacement USB")
        refresh.invoke()
        result = output.get("1.0", "end")
        assert "Replacement USB" in result and "Old cable" not in result
        assert "No match here" not in result and entry.get() == "usb"
        assert any(w.cget("text") == "Открыть на строке 3" for w in widgets(output)
                   if isinstance(w, ttk.Button))

    monkeypatch.setattr(root, "mainloop", check)
    try:
        window(exact=True)
    finally:
        root.destroy()
