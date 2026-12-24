import json

import pytest

from terrymok import note_trial


@pytest.mark.parametrize("first,second", [("usual", "terrymok"), ("terrymok", "usual")])
def test_trial_pairs_and_timing(first, second):
    answers = iter(["", "", "1", "", "", "typo", "0", "", "", "0", "", "", "1"])
    ticks = iter([1, 4, 10, 30, 40, 45, 50, 67])
    rows = note_trial.run_trial(first, ask=lambda _: next(answers), clock=lambda: next(ticks))
    assert [row["method"] for row in rows] == [first, second, second, first]
    assert [row["cue"] for row in rows] == ["symptom", "symptom", "literal", "literal"]
    assert [row["seconds"] for row in rows] == [3, 20, 5, 17]
    assert [row["found"] for row in rows] == [True, False, False, True]


def test_cli_saves_only_completed_attempts(tmp_path, monkeypatch, capsys):
    path = tmp_path / "session.json"
    responses = iter(["1"] + ["", "", "0"] * 4)
    monkeypatch.setattr("builtins.input", lambda _: next(responses))
    args = ["--output", str(path), "--first", "usual"]
    assert note_trial.main(args) == 0
    assert "найдено 0/2" in capsys.readouterr().out
    original = path.read_bytes()
    rows = json.loads(original)["attempts"]
    assert len(rows) == 4
    assert all(set(row) == {"task", "cue", "method", "found", "seconds"} for row in rows)
    with pytest.raises(SystemExit):
        note_trial.main(args)
    assert path.read_bytes() == original


def test_interrupted_trial_does_not_save(tmp_path, monkeypatch):
    path = tmp_path / "session.json"
    responses = iter(["1", ""])

    def interrupt(_):
        try:
            return next(responses)
        except StopIteration:
            raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)
    assert note_trial.main(["--output", str(path)]) == 1
    assert not path.exists()
