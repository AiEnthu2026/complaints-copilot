from agent import usage


def test_record_accumulates_per_day(tmp_path):
    db = tmp_path / "usage.db"
    usage.record(100, path=db)
    usage.record(250, path=db)
    assert usage.today_total(path=db) == 350


def test_totals_are_separate_per_timezone(tmp_path):
    db = tmp_path / "usage.db"
    usage.record(100, tz="Australia/Sydney", path=db)
    usage.record(40, tz="America/New_York", path=db)
    assert usage.today_total(tz="Australia/Sydney", path=db) == 100
    assert usage.today_total(tz="America/New_York", path=db) == 40


def test_empty_day_is_zero(tmp_path):
    assert usage.today_total(path=tmp_path / "usage.db") == 0