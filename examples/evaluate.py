"""Small deterministic QA evaluator; demonstrates how to write the metric contract."""
import argparse
import json
import os
from pathlib import Path
from statistics import mean

# Expected value, actual value, and slice.
CASES = (
    ("blue", "blue", "direct"),
    ("seven", "seven", "direct"),
    ("oak", "oak", "multi"),
    ("hybrid", "hybrid", "multi"),
    (None, None, "guard"),
    (None, None, "guard"),
)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    cases=list(CASES)
    if os.getenv("EXAMPLE_REGRESSION") == "1":
        cases[2]=("oak","elm","multi")
        cases[4]=(None,"confident wrong answer","guard")
    groups={g:[(wanted,got) for wanted,got,slice_ in cases if g==slice_]
            for g in ("direct","multi","guard")}
    metrics={f"{g}.exact":{"value":mean(a==b for a,b in pairs),"n":len(pairs)}
             for g,pairs in groups.items()}
    negatives=groups["guard"]
    metrics["guard.false_accept"]={"value":mean(got is not None for _,got in negatives),"n":len(negatives)}
    output={"schema_version":1,"dataset":"demo-qa-v1","metrics":metrics}
    args.output.write_text(json.dumps(output,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
