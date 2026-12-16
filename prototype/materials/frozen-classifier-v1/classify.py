"""Author-supplied frozen linear classifier over explicitly synthetic samples.

No training, randomness, external data or precomputed final metrics. The final
accuracy is computed from the predictions recorded for every input row.
"""

import argparse
import json
from pathlib import Path
import sys


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("samples", type=Path)
parser.add_argument("weights", type=Path)
args = parser.parse_args()
data = json.loads(args.samples.read_text(encoding="utf-8"))
model = json.loads(args.weights.read_text(encoding="utf-8"))
rows = []
for sample in data["samples"]:
    features = sample["features"]
    if len(features) != len(model["weights"]):
        raise ValueError("feature dimension does not match frozen weights")
    score = sum(x * weight for x, weight in zip(features, model["weights"])) + model["bias"]
    prediction = int(score >= model["threshold"])
    row = {"id": sample["id"], "score": score, "prediction": prediction,
           "label": sample["label"], "correct": prediction == sample["label"]}
    rows.append(row)
    print(json.dumps(row, sort_keys=True), flush=True)
if not rows:
    raise ValueError("at least one synthetic sample is required")
Path("predictions.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
print("synthetic CPU inference; frozen weights; no training", file=sys.stderr, flush=True)
accuracy = sum(row["correct"] for row in rows) / len(rows)
print(json.dumps({f'{data["benchmark"]}/accuracy': accuracy}, sort_keys=True), flush=True)
