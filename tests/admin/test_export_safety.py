"""B2 RED: CSV round-trips adversarial cells; formula bypass closed; JSON typed."""
import csv
import io
import json

from src.exports.safety import csv_text, json_rows, safe_cell


def test_csv_adversarial_round_trip():
    header = ["id", "username", "email", "active"]
    rows = [
        [1, 'q"uote,comma', "a@example.com", True],
        [2, "=1+1", "b@example.com", False],
        [3, "line\nbreak", "c@example.com", True],
    ]
    text = csv_text(header, rows)
    parsed = list(csv.reader(io.StringIO(text)))
    assert parsed[0] == header
    assert len(parsed) == 4, parsed
    for got, want in zip(parsed[1:], rows):
        assert got[0] == str(want[0]), got
    # quote/comma cell round-trips into exactly one cell
    assert parsed[1][1] == 'q"uote,comma', parsed[1]
    # formula cell is neutralized: must not start with a trigger
    assert not parsed[2][1].startswith("="), parsed[2]
    assert "1+1" in parsed[2][1], parsed[2]


def test_nul_formula_bypass_closed():
    defended = safe_cell("\x00=1+1")
    assert defended != "=1+1"
    assert not defended.startswith("="), defended


def test_json_preserves_types():
    payload = json_rows(["id", "active"], [[1, True], [2, False]])
    data = json.loads(payload)
    assert data["columns"] == ["id", "active"]
    assert data["rows"][0] == [1, True], data
