from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from gate import ContractError, gate, load, validate_metrics, validate_policy, within

ROOT=Path(__file__).resolve().parents[1]


class GateTests(unittest.TestCase):
    def setUp(self):
        self.base=validate_metrics(load(ROOT/"examples/baseline.json"))
        self.policy=validate_policy(load(ROOT/"examples/policy.json"))

    def test_passes_and_records_loss_sign_for_both_directions(self):
        self.assertTrue(gate(self.base,self.policy,self.base)["passed"])
        candidate=deepcopy(self.base)
        candidate["metrics"]["guard.false_accept"]["value"]=.5
        candidate["metrics"]["multi.exact"]["value"]=.5
        result=gate(candidate,self.policy,self.base)
        self.assertFalse(result["passed"])
        self.assertEqual([x["loss"] for x in result["checks"]],[0,.5,.5])

    def test_fail_closed_missing_metric_short_slice_and_dataset_drift(self):
        small=deepcopy(self.base)
        del small["metrics"]["multi.exact"]
        small["metrics"]["guard.false_accept"]["n"]=1
        result=gate(small,self.policy,self.base)
        self.assertFalse(result["passed"])
        self.assertIn("missing candidate metric",result["checks"][2]["reasons"])
        self.assertIn("candidate sample below minimum",result["checks"][1]["reasons"])
        small["dataset"]="other-data"
        self.assertIn("dataset version mismatch",gate(small,self.policy,self.base)["errors"][0])

    def test_baseline_required_only_for_regression_rule(self):
        self.assertFalse(gate(self.base,self.policy,None)["passed"])
        floor=deepcopy(self.policy)
        for rule in floor["rules"].values():
            rule.pop("max_regression",None)
        self.assertTrue(gate(self.base,floor,None)["passed"])

    def test_changed_counts_dont_pass_a_paired_proxy(self):
        c=deepcopy(self.base)
        c["metrics"]["multi.exact"]["n"]=3
        self.assertFalse(gate(c,self.policy,self.base)["passed"])

    def test_nan_bool_and_zero_samples_rejected(self):
        for value,n in [(float("nan"),1),(True,1),(.1,0),(.1,False)]:
            data={"schema_version":1,"dataset":"x","metrics":{"metric":{"value":value,"n":n}}}
            with self.subTest(value=value,n=n), self.assertRaises(ContractError):
                validate_metrics(data)

    def test_metric_names_cannot_inject_summary_markup(self):
        raw={"schema_version":1,"dataset":"demo","metrics":{"a|b":{"value":1,"n":1}}}
        with self.assertRaises(ContractError):
            validate_metrics(raw)

    def test_duplicate_keys_and_invalid_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"data.json"
            p.write_text('{"k":1,"k":2}',encoding="utf-8")
            with self.assertRaises(ContractError):
                load(p)
        with self.assertRaises(ContractError):
            within(ROOT,"../outside")
        with self.assertRaises(ContractError):
            within(ROOT,"/tmp/outside")

    def test_local_negative_returns_one_and_report_survives(self):
        with tempfile.TemporaryDirectory() as tmp:
            finished=subprocess.run(
                [sys.executable,"gate.py","local","--entry","examples/evaluate.py",
                 "--policy","examples/policy.json","--baseline","examples/baseline.json","--report-dir",tmp],
                cwd=ROOT,env=os.environ|{"EXAMPLE_REGRESSION":"1"},capture_output=True,check=False)
            self.assertEqual(finished.returncode,1)
            for f in ("execution.json","metrics.json","gate.json","summary.md"):
                self.assertTrue((Path(tmp)/f).is_file())
            data=json.loads((Path(tmp)/"gate.json").read_text())
            self.assertFalse(data["passed"])
            self.assertEqual([c["metric"] for c in data["checks"] if c["reasons"]],
                             ["guard.false_accept","multi.exact"])

    def test_missing_evaluator_still_writes_failure_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            finished=subprocess.run(
                [sys.executable,"gate.py","local","--entry","missing.py",
                 "--policy","examples/policy.json","--report-dir",tmp],
                cwd=ROOT,capture_output=True,check=False)
            self.assertEqual(finished.returncode,1)
            self.assertIn("invalid_evaluation",(Path(tmp)/"summary.md").read_text())

    def test_workflow_command_output_contains_no_raw_input(self):
        self.assertNotIn("eval-raw",(ROOT/"action.yml").read_text(encoding="utf-8"))


if __name__=="__main__":
    unittest.main()
