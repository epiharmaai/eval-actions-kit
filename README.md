# Eval Actions Kit

Three reusable steps for an evaluation job, independent of the model, framework, or task:

1. **Run an evaluator.** Your Python adapter emits versioned aggregate metrics; this action validates output, enforces a timeout, and doesn't forward raw evaluator logs.
2. **Gate the change.** Check absolute limits, change from the baseline, and minimum slice sizes, in both metric directions. Missing metrics, mismatched dataset IDs or sample counts, invalid values, crashes, and timeouts fail closed.
3. **Keep the evidence.** Post a Markdown job summary and retain JSON/Markdown artifacts for seven days, including on regression. No PR comments, secrets, or issue/pull-request write permissions.

## Install in another repo

Copy [the consumer workflow](examples/consumer-workflow.yml) or call the composite action from an existing job after checkout, Python setup, and installation of your evaluator's pinned dependencies:

```yaml
- uses: epiharmaai/eval-actions-kit@main
  with:
    evaluator: eval/evaluate.py
    policy: .eval-control/eval/policy.json
    baseline: .eval-control/eval/baseline.json
    artifact-name: pr-eval
```

Pin the action to a reviewed full commit SHA before enforcing in production. In a matrix use a unique artifact name per invocation. The example checks out the **PR base SHA** into `.eval-control` for policy and baseline, so a normal PR edit to the candidate policy cannot silently lower the bar. Keep dependency installation, model credentials, and infrastructure in the caller, not this action.

If you use a private copy of this action, external consumers require access under [Settings → Actions → General → Access](https://docs.github.com/en/actions/how-tos/reuse-automations/share-across-private-repositories). Scope it to the authorized repositories/account; GitHub warns that external collaborators in consumer repositories may see workflow logs. Alternatively vendor `action.yml` and `gate.py` and use a local action. The artifact step targets GitHub.com and uses [upload-artifact v6](https://github.com/actions/upload-artifact); do not assume it works on GitHub Enterprise Server. Self-hosted runners also need Node 24 action support.

### Metric contract

The evaluator is a workspace-relative Python file called with `--output PATH`. Emit only aggregate measurements, with a stable suite ID and the effective denominator per metric:

```json
{
  "schema_version": 1,
  "dataset": "qa-fixture-v1",
  "metrics": {
    "multihop.grounded": {"value": 0.91, "n": 120},
    "negative.false_accept": {"value": 0.02, "n": 200}
  }
}
```

For each metric, the policy defines `direction` (`higher` or `lower`), `min_n`, and at least one of `limit` (absolute floor or ceiling) and `max_regression` (allowed deterioration in the metric's **own units**, not a relative percent). A regression rule requires a baseline metric and the same denominator. Equality of counts is not equality of samples: set `dataset` to a version/fingerprint of the frozen cases and aggregation contract. Extra metrics are accepted but not gated unless listed in policy.

The included [RAG Context Lab adapter](examples/rag_lab_adapter.py) exports grounded overall/distributed/guardrail rates, bad trajectories, and mean tool calls from the existing evaluation. Copy the adapter to that project's root, point this action at it, and adapt the [sample policy](examples/rag_lab_policy.json) and [baseline](examples/rag_lab_baseline.json). It does not import data or make a model call when running the gate itself.

### Local and hosted verification

```sh
python -m unittest discover -s tests -v
python gate.py local --entry examples/evaluate.py --baseline examples/baseline.json --policy examples/policy.json --report-dir .eval-output/pass
EXAMPLE_REGRESSION=1 python gate.py local --entry examples/evaluate.py --baseline examples/baseline.json --policy examples/policy.json --report-dir .eval-output/fail
```

The unit tests and the normal gate invocation should succeed (exit 0). The final, deliberately regressing invocation (`EXAMPLE_REGRESSION=1`) must exit 1 and leave the report in place: the demo changed one multi-hop answer and wrongly answered one negative question. The hosted smoke test exercises the actual composite action both ways and asserts that these two checks failed, while the smoke job itself stays green. The negative control uses `continue-on-error` only in the smoke test, **never** in the production caller.

## What this action intentionally doesn't do

- It is a deterministic contract and gate, not a harness for writing new judge prompts. If a judge is used upstream, freeze model and rubric versions, keep separate human calibration/test data, and track judge coverage and disagreement before using it as a block.
- It doesn't compute significance from aggregate scores. For noisy model comparisons, perform paired bootstrap/resampling in the evaluator and emit an appropriate conservative bound as a separate metric. Keep slow paid experiments in a separate trusted job with budgets.
- It runs the caller's evaluator as code. No shell is used to launch it and normal workflow command-file variables are removed, but this is **not a sandbox**. No secrets or privileged tokens on untrusted PRs; don't use `pull_request_target` to run a PR's code. A malicious evaluator can forge valid-looking metrics or read files available to the job. For adversarial contributions, keep the evaluator, criteria and held-out labels in a separately trusted job and isolate candidate execution. Never save raw prompts, responses, secrets, or sensitive identifiers as action artifacts.
