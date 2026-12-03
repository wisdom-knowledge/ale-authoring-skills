"""Read-only ALE 7+3 gate. Exit 0: PASS/PASS_PREFLIGHT, 1: FAIL, 2: BLOCKED.

Checks declared evidence, expert decisions and counts, not their semantic truth.
Optional combined preflight keeps the existing six-field rubric contract unchanged.
"""
import argparse
import json
from pathlib import Path
import sys

from check_rubric import check_files, require, text, validate_basis
from judge_weight_check import read_json
from materials import load_materials

MINIMUM = {"sota_only": 7, "both_failed": 3}
EXIT = {"PASS": 0, "PASS_PREFLIGHT": 0, "FAIL": 1, "BLOCKED": 2}


def local_file(root, name):
    require(text(name) and not Path(name).is_absolute(), "evidence file must be session-relative")
    path = (root / name).resolve()
    require(path.is_relative_to(root), "evidence path outside session")
    if not path.is_file() or path.stat().st_size == 0:
        raise OSError(f"missing/empty evidence file: {name}")
    return path


def check_observation(obs, root, output_state, label):
    require(isinstance(obs, dict) and set(obs) == {"state", "kind", "file", "locator", "observation"},
            f"{label}: invalid observation fields")
    require(obs["state"] in ("pass", "fail", "unknown"), f"{label}: invalid state")
    require(text(obs["observation"]), f"{label}: missing observation")
    if obs["state"] == "unknown":
        require(obs["kind"] == "unknown", f"{label}: unknown must use unknown kind")
        return
    require(obs["kind"] in ("artifact", "trace", "empty_output"), f"{label}: invalid evidence kind")
    require(text(obs["locator"]), f"{label}: missing locator")
    local_file(root, obs["file"])
    if obs["kind"] == "empty_output":
        require(output_state == "not_produced" and obs["state"] == "fail",
                f"{label}: empty-output evidence requires confirmed non-delivery and fail")
    if obs["kind"] == "artifact":
        require(output_state == "provided", f"{label}: artifact evidence requires provided output")


def check_eligibility(path):
    path = Path(path).resolve()
    root = path.parent
    data = read_json(path)
    require(isinstance(data, dict) and set(data) == {"task_id", "outputs", "review_complete", "review_note", "points"},
            "invalid eligibility record fields")
    require(text(data["task_id"]) and text(data["review_note"]), "task_id/review_note required")
    require(type(data["review_complete"]) is bool, "review_complete must be boolean")
    outputs = data["outputs"]
    require(isinstance(outputs, dict) and set(outputs) == {"sota", "seed"}, "fixed sota/seed roles required")
    for state in outputs.values():
        require(state in ("provided", "not_produced", "unknown"), "invalid output state")
    # Use the assistant-owned Workbench role map; legacy intake manifests are diagnostic compatibility only.
    materials = load_materials(root)
    if materials is not None:
        require(data["task_id"] == materials["task_id"], "task_id does not match rubric materials")
        require(outputs == materials["outputs"], "output state conflicts with rubric materials")
    manifest_path = root / "session.json"
    if materials is None and manifest_path.is_file():
        manifest = read_json(manifest_path)
        if not isinstance(manifest, dict) or not {"uuid", "roles"} <= manifest.keys():
            manifest = None
    else:
        manifest = None
    if manifest is not None:
        require(data["task_id"] == manifest["uuid"], "task_id does not match session UUID")
        for role in ("sota", "seed"):
            state = manifest["roles"][role + "_output"]["delivery_state"]
            require((outputs[role] == "not_produced") == (state == "not_produced"),
                    f"{role}: empty output declaration conflicts with intake")
            if state in ("unreadable", "unresolved"):
                require(outputs[role] == "unknown", f"{role}: unresolved output must remain unknown until manifest updated")
    require(isinstance(data["points"], list), "points must be an array")
    counts = {"sota_only": 0, "both_failed": 0, "both_passed": 0, "seed_only": 0, "unresolved": 0}
    buckets = {key: [] for key in counts}
    pairs = {("pass", "fail"): "sota_only", ("fail", "fail"): "both_failed",
             ("pass", "pass"): "both_passed", ("fail", "pass"): "seed_only"}
    ids, keys, criteria = set(), set(), set()
    for p in data["points"]:
        require(isinstance(p, dict) and set(p) == {"id", "criterion", "independence_key", "basis", "sota", "seed", "expert_confirmation", "disposition", "reason"}, "invalid candidate fields")
        for f in ("id", "criterion", "independence_key", "reason"):
            require(text(p[f]), f"empty candidate {f}")
        pid = p["id"]
        require(pid == pid.strip() and pid not in ids, f"duplicate/invalid point id: {pid}")
        ids.add(pid)
        require(p["disposition"] in ("accepted", "pending", "merged", "excluded"), f"{pid}: invalid disposition")
        conf = p["expert_confirmation"]
        require(isinstance(conf, dict) and set(conf) == {"status", "note"} and conf["status"] in ("confirmed", "pending", "rejected") and text(conf["note"]), f"{pid}: invalid expert confirmation")
        # Rejected/merged items remain in the audit trail but never contribute.
        if p["disposition"] in ("merged", "excluded"):
            continue
        if p["disposition"] == "pending":
            counts["unresolved"] += 1
            buckets["unresolved"].append(pid)
            continue
        require(conf["status"] == "confirmed", f"{pid}: accepted point must be expert-confirmed")
        require(isinstance(p["basis"], list), f"{pid}: basis must be an array")
        for ref in p["basis"]:
            require(isinstance(ref, dict), f"{pid}: invalid basis")
            local_file(root, ref.get("file"))
        validate_basis({pid: p["basis"]}, {pid}, root)
        key = " ".join(p["independence_key"].casefold().split())
        criterion = " ".join(p["criterion"].casefold().split())
        require(key not in keys and criterion not in criteria, f"{pid}: duplicate accepted independence key/criterion; merge first")
        keys.add(key)
        criteria.add(criterion)
        for role in ("sota", "seed"):
            check_observation(p[role], root, outputs[role], f"{pid}.{role}")
        bucket = pairs.get((p["sota"]["state"], p["seed"]["state"]), "unresolved")
        counts[bucket] += 1
        buckets[bucket].append(pid)
    deficits = {k: max(0, minimum - counts[k]) for k, minimum in MINIMUM.items()}
    if not any(deficits.values()):
        status = "PASS"
    elif not data["review_complete"] or counts["unresolved"] or "unknown" in outputs.values():
        status = "BLOCKED"
    else:
        status = "FAIL"
    return {"status": status, "task_id": data["task_id"], "counts": counts, "minimum": MINIMUM,
            "deficits": deficits, "point_ids": buckets, "review_complete": data["review_complete"],
            "scope": "Declared 7+3 evidence and confirmations only; not semantic truth, expert identity, independence beyond declared keys, or evaluator execution."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eligibility", type=Path)
    parser.add_argument("--rubric", type=Path)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args(argv)
    try:
        require(bool(args.rubric) == bool(args.review), "combined check requires both --rubric and --review")
        report = check_eligibility(args.eligibility)
        if args.rubric and report["status"] == "PASS":
            root = args.eligibility.resolve().parent
            require(args.rubric.resolve().parent == root and args.review.resolve().parent == root,
                    "combined inputs must be in the same session directory")
            draft = check_files(args.rubric, args.review)
            report["eligibility_status"] = "PASS"
            report["rubric_preflight"] = draft
            report["status"] = "PASS_PREFLIGHT" if draft["status"] == "PASS_DRAFT" else draft["status"]
    except (OSError, ValueError, TypeError, KeyError, ImportError, AttributeError) as exc:
        report = {"status": "BLOCKED", "error": str(exc), "scope": "Missing or invalid verification record; not a confirmed ineligible task."}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return EXIT[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
