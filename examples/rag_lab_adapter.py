"""Copy to RAG Context Lab's repository root; requires that project's dependencies."""
import argparse
import json
from pathlib import Path

from evalops import evaluate


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report=evaluate()
    row=report["systems"]["adaptive"]
    n=len(row["rows"])
    distributed=sum(r["slice"]=="distributed" for r in row["rows"])
    guardrail=sum(r["slice"]=="guardrail" for r in row["rows"])
    metrics={
        "all.grounded":{"value":row["grounded"]/n,"n":n},
        "distributed.grounded":{"value":row["distributed"]/distributed,"n":distributed},
        "guardrail.grounded":{"value":row["guardrails"]/guardrail,"n":guardrail},
        "all.invalid_trajectory_rate":{"value":row["trajectory_invalid"]/n,"n":n},
        "all.mean_search_calls":{"value":row["search_calls"]/n,"n":n},
    }
    args.output.write_text(json.dumps({"schema_version":1,"dataset":"rag-lab-fixture-v1",
                                       "metrics":metrics},indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
