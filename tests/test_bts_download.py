import io
import zipfile
from datetime import date

import pytest

from delay_radar.ingest import bts_download as d


def make_zip(name="x.csv", body="a,b\n1,2\n") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, body)
    return buf.getvalue()


class Resp:
    def __init__(self, status=200, content=b""):
        self.status_code, self.content = status, content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class Session:
    def __init__(self, responses):
        self.responses, self.urls = responses, []

    def get(self, url, timeout=None):
        self.urls.append(url)
        return self.responses[url.rsplit("_", 2)[-2] + "-" + url.rsplit("_", 1)[-1][:-4]]


def test_months_between_crosses_year_end():
    assert d.months_between((2025, 11), (2026, 2)) == [(2025, 11), (2025, 12), (2026, 1), (2026, 2)]


def test_filename_matches_bts_pattern():
    assert d.filename(2026, 8) == "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_8.zip"


def test_have_reads_months_from_filenames(tmp_path):
    (tmp_path / d.filename(2026, 1)).write_bytes(b"x")
    (tmp_path / d.filename(2025, 12)).write_bytes(b"x")
    (tmp_path / "notes.txt").write_text("ignore me")
    assert d.have(tmp_path) == {(2026, 1), (2025, 12)}


def test_missing_months_skips_existing_and_respects_lag(tmp_path):
    (tmp_path / d.filename(2026, 8)).write_bytes(b"x")
    today = date(2026, 11, 9)   # lag of 1 month -> newest month considered is October
    assert d.missing_months(tmp_path, (2026, 8), today) == [(2026, 9), (2026, 10)]


def test_missing_months_lag_wraps_into_previous_year(tmp_path):
    assert d.missing_months(tmp_path, (2025, 12), date(2026, 1, 5)) == [(2025, 12)]


def test_download_saves_valid_zip_and_leaves_no_part_file(tmp_path):
    s = Session({"2026-9": Resp(200, make_zip())})
    p = d.download(2026, 9, tmp_path, s)
    assert p == tmp_path / d.filename(2026, 9) and p.exists()
    assert not list(tmp_path.glob("*.part"))


def test_404_means_not_published_yet(tmp_path):
    assert d.download(2026, 10, tmp_path, Session({"2026-10": Resp(404)})) is None
    assert not list(tmp_path.iterdir())


def test_truncated_download_is_rejected_and_not_kept(tmp_path):
    cut = make_zip()[:40]
    with pytest.raises(Exception):
        d.download(2026, 9, tmp_path, Session({"2026-9": Resp(200, cut)}))
    assert not list(tmp_path.iterdir())


def test_server_error_raises(tmp_path):
    with pytest.raises(RuntimeError):
        d.download(2026, 9, tmp_path, Session({"2026-9": Resp(500)}))


def test_download_missing_reports_both_outcomes(tmp_path):
    s = Session({"2026-9": Resp(200, make_zip()), "2026-10": Resp(404)})
    r = d.download_missing(tmp_path, (2026, 9), date(2026, 11, 9), s)
    assert r == {"downloaded": ["2026-09"], "not_published": ["2026-10"]}
