def test_cover_letter_no_hardcoded_pii():
    text = open("src/apply/cover_letter.py", encoding="utf-8").read()
    assert "mdmnb435@gmail.com" not in text
    assert "+880 1913-619685" not in text
    assert "Dhaka, Bangladesh  |" not in text

def test_main_guard_sqlite_only():
    text = open("src/main.py", encoding="utf-8").read()
    assert 'if "sqlite" in' in text and "init_models()" in text
