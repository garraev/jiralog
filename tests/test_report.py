from datetime import datetime

from jiralog.report import save_report

REPORTS = {"success": ["ok"], "skipped": [], "failed": []}
FILE_DATE = datetime(2026, 12, 21)


def _save(reports_dir):
    save_report(REPORTS, 60, "2026-12-21T06:00:00.000+0000", 1, False, FILE_DATE, str(reports_dir))


def test_save_report_creates_plain_name_first(tmp_path):
    _save(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["21.12.2026_report.txt"]


def test_save_report_keeps_existing_and_adds_time_prefix(tmp_path):
    existing = tmp_path / "21.12.2026_report.txt"
    existing.write_text("old", encoding="utf-8")

    _save(tmp_path)

    assert existing.read_text(encoding="utf-8") == "old"
    new_files = [p.name for p in tmp_path.iterdir() if p != existing]
    assert len(new_files) == 1
    prefix, rest = new_files[0].split("_", 1)
    assert rest == "21.12.2026_report.txt"
    datetime.strptime(prefix, "%H-%M-%S")
