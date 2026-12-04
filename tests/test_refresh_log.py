import csv

from pipeline import build


def _snap(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ubigeo", "ano", "semana", "tipo_dx", "n"])
        w.writerows(rows)


def test_refresh_log_diffs_consecutive_snapshots(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "SNAPSHOTS", tmp_path)
    _snap(tmp_path / "2026-11-14.csv", [("150132", 2026, 44, "C", 10), ("150132", 2026, 45, "P", 3)])
    _snap(tmp_path / "2026-11-21.csv", [
        ("150132", 2026, 44, "C", 12),   # +2 backfilled into an older week
        ("150132", 2026, 45, "P", 2),    # -1 (reclassified / discarded)
        ("150132", 2026, 46, "C", 5),    # +5 new week
        ("070101", 2026, 46, "P", 1),    # +1 new district
    ])
    (entry,) = build.refresh_log(2026)
    assert entry["date"] == "2026-11-21" and entry["previous"] == "2026-11-14"
    assert entry["added"] == 7
    assert entry["by_district"] == {"150132": 6, "070101": 1}
    assert entry["by_week"] == {44: 2, 45: -1, 46: 6}


def test_single_snapshot_gives_empty_log(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "SNAPSHOTS", tmp_path)
    _snap(tmp_path / "2026-11-21.csv", [("150132", 2026, 46, "C", 5)])
    assert build.refresh_log(2026) == []
