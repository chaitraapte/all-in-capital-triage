"""Loads the hand-built 'stated' thesis (case/thesis_v0.json). The 'revealed'
thesis -- what the backtest against the 12 memos actually implies the fund
rewards -- is *computed*, not hand-written: evals/harness.py produces it as
part of its backtest run and writes it to evals/results/latest.json. This
module just loads both for the UI/API to serve side by side."""
import json


def load_stated_thesis(case_dir):
    with open(case_dir / "thesis_v0.json") as f:
        return json.load(f)


def load_revealed_thesis(results_dir):
    """Returns None if the harness has not been run yet."""
    path = results_dir / "latest.json"
    if not path.exists():
        return None
    with open(path) as f:
        data = json.load(f)
    return data.get("revealed_thesis")
