"""Deterministic labelled scenario replay. Not a model accuracy experiment."""

import json
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from claims import store

with tempfile.TemporaryDirectory() as d:
    store.DB = Path(d) / "cases.db"
    store.init()
    durations = []
    correct = 0
    start = time.monotonic()
    for i in range(100):
        case = i % 5
        doc = store.sample(
            2041 if case != 4 else 9999,
            18,
            1000 + i,
            80000 if case == 2 else 18500,
            "theft" if case == 3 else "glass",
        )
        before = time.monotonic()
        c = store.submit(doc, False)
        durations.append(1000 * (time.monotonic() - before))
        correct += int(c["status"] == ("Ready" if case < 2 else "Exception"))
    print(
        json.dumps(
            dict(
                total=len(durations),
                matched_expected_route=correct,
                median_ms=round(median(durations), 2),
                seconds=round(time.monotonic() - start, 2),
            ),
            indent=2,
        )
    )
    assert correct == 100
