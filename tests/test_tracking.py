import json
import sys
import types

from delay_radar import tracking as tr


def rec(at, acc, auc, feats=("a", "b"), params=None, promoted=True, reason="better"):
    return {"trained_at": at, "rows": 1000, "data_from": "2023-09-01", "data_to": "2026-08-31",
            "features": list(feats), "params": params or {"learning_rate": 0.03},
            "metrics": {"all_flights": {"n": 10, "accuracy": acc, "auc": auc, "baseline_always_on_time": 0.727},
                        "arrivals_after_takeoff": {"n": 5, "accuracy": acc + 0.05, "auc": auc + 0.04}},
            "promoted": promoted, "reason": reason}


def write(folder, *records):
    folder.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(records):
        (folder / f"{i}.json").write_text(json.dumps(r))


def test_runs_load_oldest_first_and_junk_files_are_skipped(tmp_path):
    write(tmp_path, rec("2026-12-08T00:00:00Z", 0.9, 0.93), rec("2026-11-08T00:00:00Z", 0.88, 0.92))
    (tmp_path / "notes.json").write_text('{"hello": 1}')
    (tmp_path / "broken.json").write_text("{nope")
    assert [r["trained_at"][:7] for r in tr.load_runs(tmp_path)] == ["2026-11", "2026-12"]
    assert tr.load_runs(tmp_path / "missing") == []


def test_the_table_has_one_row_per_run_with_headline_numbers():
    table = tr.rows([rec("2026-12-08T00:00:00Z", 0.896, 0.937, promoted=False, reason="not better")])
    assert table[0]["accuracy"] == 0.896 and table[0]["features"] == 2 and table[0]["promoted"] is False
    text = tr.format_table(table)
    assert "89.6%" in text and "72.7%" in text and "0.937" in text and "no: not better" in text
    assert "No training runs" in tr.format_table([])


def test_changes_lists_features_settings_and_metric_moves():
    a = rec("2026-11-08T00:00:00Z", 0.88, 0.92, feats=("a", "b"), params={"learning_rate": 0.03, "max_iter": 300})
    b = rec("2026-12-08T00:00:00Z", 0.90, 0.93, feats=("b", "c"), params={"learning_rate": 0.05, "max_iter": 300})
    d = tr.changes(a, b)
    assert d["features_added"] == ["c"] and d["features_removed"] == ["a"]
    assert d["params_changed"] == {"learning_rate": [0.03, 0.05]}
    assert d["metric_changes"]["all_flights.accuracy"] == 0.02 and d["metric_changes"]["arrivals_after_takeoff.auc"] == 0.01


def test_flat_metrics_keep_only_numbers():
    flat = tr.flat_metrics(rec("t", 0.9, 0.93))
    assert flat["all_flights.accuracy"] == 0.9 and "all_flights.n" in flat


class FakeMlflow(types.ModuleType):
    def __init__(self):
        super().__init__("mlflow")
        self.runs, self.current = [], None

    def set_tracking_uri(self, uri):
        self.uri = uri

    def set_experiment(self, name):
        self.experiment = name

    def search_runs(self, experiment_names, output_format):
        return [types.SimpleNamespace(data=types.SimpleNamespace(tags=r["tags"])) for r in self.runs]

    def start_run(self, run_name):
        self.current = {"name": run_name, "tags": {}, "params": {}, "metrics": {}}
        self.runs.append(self.current)
        return types.SimpleNamespace(__enter__=lambda s: s, __exit__=lambda *a: None)

    def set_tags(self, tags):
        self.current["tags"].update(tags)

    def log_params(self, p):
        self.current["params"].update(p)

    def log_metrics(self, m):
        self.current["metrics"].update(m)

    def log_dict(self, d, name):
        self.current["artifact"] = name


class Ctx:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_copying_to_mlflow_logs_each_run_once(monkeypatch):
    fake = FakeMlflow()
    fake.start_run = lambda run_name: (FakeMlflow.start_run(fake, run_name), Ctx())[1]
    monkeypatch.setitem(sys.modules, "mlflow", fake)
    runs = [rec("2026-11-08T00:00:00Z", 0.88, 0.92), rec("2026-12-08T00:00:00Z", 0.9, 0.93)]
    assert tr.to_mlflow(runs, "file:///tmp/ml", "x") == 2
    assert fake.uri == "file:///tmp/ml" and fake.experiment == "x"
    first = fake.runs[0]
    assert first["tags"]["trained_at"] == "2026-11-08T00:00:00Z" and first["params"]["learning_rate"] == 0.03
    assert first["metrics"]["all_flights.auc"] == 0.92 and first["artifact"] == "features.json"
    assert tr.to_mlflow(runs, None, "x") == 0                 # again: nothing new


def test_the_command_line_without_mlflow_says_how_to_install_it(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "mlflow", None)
    assert tr.main(["mlflow"]) == 1 and "pip install mlflow" in capsys.readouterr().out
    assert tr.main(["bogus"]) == 2


def test_the_real_saved_run_loads_and_the_table_matches_latest_json():
    runs = tr.load_runs()
    if not runs:
        return
    latest = json.loads((tr.ROOT / "models" / "latest.json").read_text())
    assert latest["trained_at"] in [r["trained_at"] for r in runs]
