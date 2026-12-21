"""Command-line entry points and error branches that the main tests do not walk through."""
import json

import pytest

from delay_radar import doctor, freshness, registry


def test_freshness_main_prints_the_status_and_exits_with_the_reason_when_stale(monkeypatch, capsys):
    import io
    from datetime import datetime, timedelta, timezone
    stamp = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M")

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(freshness.urllib.request, "urlopen",
                        lambda url, timeout=None: Resp(json.dumps({"generated_at_utc": stamp}).encode()))
    freshness.main(["http://x/data.json"])
    assert f"Fresh: last built {stamp} UTC" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="Page is stale"):
        freshness.main(["http://x/data.json", "--max-minutes", "5"])


def test_freshness_says_it_cannot_read_a_broken_or_unreachable_file(monkeypatch):
    def boom(url):
        raise OSError("connection refused")
    with pytest.raises(SystemExit, match="Cannot read the build time"):
        freshness.check("http://x", fetch=boom)
    with pytest.raises(SystemExit, match="Cannot read the build time"):
        freshness.check("http://x", fetch=lambda url: {"nope": 1})


def test_registry_check_mode_reports_a_match_a_mismatch_and_a_broken_record(tmp_path, monkeypatch, capsys):
    model = tmp_path / "live.joblib"
    model.write_bytes(b"model-bytes")
    monkeypatch.setattr(registry, "MODELS", tmp_path)
    assert registry.main([]) == 0 and "Wrote" in capsys.readouterr().out
    assert registry.main(["--check"]) == 0 and "matches its record" in capsys.readouterr().out
    model.write_bytes(b"changed")
    assert registry.main(["--check"]) == 1 and "does not match its checksum" in capsys.readouterr().out
    (tmp_path / registry.NAME).write_text("{not json")
    assert "is not valid" in registry.problem(model)
    (tmp_path / registry.NAME).write_text(json.dumps({"models": [{"file": "other.joblib", "sha256": "x"}]}))
    assert registry.problem(model) is None                     # no record for this file: nothing to compare


def test_doctor_main_prints_a_verdict_and_returns_the_number_of_problems_as_an_exit_code(monkeypatch, capsys):
    monkeypatch.setattr(doctor, "check", lambda: [("ok", "Python 3.12"), ("warn", "duckdb is not installed")])
    assert doctor.main() == 0
    out = capsys.readouterr().out
    assert "ok    Python 3.12" in out and "warn  duckdb is not installed" in out and out.rstrip().endswith("Ready to go.")
    monkeypatch.setattr(doctor, "check", lambda: [("error", "pandas 3 installed")])
    assert doctor.main() == 1 and "FIX   pandas 3 installed" in capsys.readouterr().out


def test_doctor_flags_a_model_that_does_not_match_its_checksum(tmp_path):
    (tmp_path / "requirements.txt").write_text("")
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "live.joblib").write_bytes(b"abc")
    (tmp_path / "models" / "registry.json").write_text(json.dumps({"models": [{"file": "live.joblib", "sha256": "0" * 64}]}))
    got = doctor.check(tmp_path, version=(3, 12), prefix="/v", base_prefix="/b", get=lambda n: "1")
    assert ("error", "The saved live model does not match models/registry.json") in got
    assert doctor.wanted_python(tmp_path) is None
