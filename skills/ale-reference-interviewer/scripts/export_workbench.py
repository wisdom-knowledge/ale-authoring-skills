"""Export a versioned authoring draft for ALE Workbench, without signing."""
import argparse
import json
import sys
from pathlib import Path

LIMITS = {"prompt": 30000, "economicValue": 10000, "steps": 10000,
          "title": 120, "softwareVersion": 200, "description": 12000,
          "system": 80, "domain": 200}
ALLOWED = set(LIMITS) | {"economic_value", "software", "criteria", "rubrics", "status", "notes"}
CATALOG = json.loads((Path(__file__).resolve().parents[1] / "references/workbench-catalog.json").read_text(encoding="utf-8"))
DOMAINS = tuple(CATALOG["domains"])


def normalize(value, *, allow_missing_domain=False):
    if not isinstance(value, dict):
        raise ValueError("Input must be a JSON object")
    if "schema" in value:
        if set(value) != {"schema", "version", "draft"} or value["schema"] != "ale-authoring-result/v1":
            raise ValueError("Unsupported authoring schema")
        if type(value["version"]) is not int or not 1 <= value["version"] <= 9007199254740991:
            raise ValueError("Invalid content version")
        value = value["draft"]
    elif "draft" in value:
        if set(value) != {"reply", "draft"} or not isinstance(value["reply"], str) or len(value["reply"]) > 30000:
            raise ValueError("Invalid host response")
        value = value["draft"]
    if not isinstance(value, dict) or set(value) - ALLOWED:
        raise ValueError("Unexpected draft fields")
    draft = dict(value)
    if "economic_value" in draft:
        if "economicValue" in draft and draft["economicValue"] != draft["economic_value"]:
            raise ValueError("Conflicting economic value fields")
        draft["economicValue"] = draft.pop("economic_value")
    steps = draft.get("steps")
    if isinstance(steps, list):
        if not 1 <= len(steps) <= 100 or any(not isinstance(s, str) or not s.strip() for s in steps):
            raise ValueError("Invalid steps")
        draft["steps"] = "\n".join(steps)
    for field, limit in LIMITS.items():
        if field not in draft:
            if field in ("prompt", "economicValue", "steps"):
                raise ValueError("Missing " + field)
            continue
        if not isinstance(draft[field], str) or len(draft[field]) > limit:
            raise ValueError("Invalid " + field)
        if field in ("prompt", "economicValue", "steps") and not draft[field].strip():
            raise ValueError("Empty " + field)
    if "software" in draft:
        items = draft["software"]
        if not isinstance(items, list) or len(items) > 20 or any(not isinstance(s, str) or not 1 <= len(s) <= 80 for s in items):
            raise ValueError("Invalid software")
    if draft.get("rubrics", []) != []:
        raise ValueError("Authoring export cannot include Rubric items")
    if "criteria" in draft:
        from export_json import validate
        checked = {k: v for k, v in draft.items() if k not in ("status", "notes")}
        checked.update(title=draft.get("title", ""), software=draft.get("software") or ["validation-only"],
                       softwareVersion=draft.get("softwareVersion", ""), description=draft.get("description", ""), rubrics=[])
        validate(checked)
    if "status" in draft and (not isinstance(draft["status"], str) or len(draft["status"]) > 200):
        raise ValueError("Invalid status")
    if "notes" in draft:
        notes = draft["notes"]
        if not isinstance(notes, list) or len(notes) > 30 or any(not isinstance(n, str) or len(n) > 4000 for n in notes):
            raise ValueError("Invalid notes")
    domain = draft.get("domain", "").strip()
    if domain and domain not in DOMAINS:
        raise ValueError("领域不匹配，请选择标准值：" + "、".join(DOMAINS))
    if not domain:
        if not allow_missing_domain:
            raise ValueError("缺少领域，请先确认：" + "、".join(DOMAINS) + "。仅在用户明确要求未完成草稿时使用 --draft")
        draft.pop("domain", None)
    else:
        draft["domain"] = domain
    return draft


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", type=int, default=1)
    parser.add_argument("--draft", action="store_true", help="仅用户明确要求未完成草稿时使用，允许缺少领域")
    args = parser.parse_args()
    if not 1 <= args.version <= 9007199254740991:
        parser.error("version must be a positive safe integer")
    if args.input.resolve() == args.output.resolve():
        parser.error("output must differ from input")
    try:
        draft = normalize(json.loads(args.input.read_text(encoding="utf-8-sig")), allow_missing_domain=args.draft)
    except ValueError as error:
        parser.error(str(error))
    if args.draft and "domain" not in draft:
        print("已导出未完成草稿：缺少领域，导入 Workbench 时需要补选。", file=sys.stderr)
    result = {"schema": "ale-authoring-result/v1", "version": args.version, "draft": draft}
    if args.output.exists():
        if json.loads(args.output.read_text(encoding="utf-8-sig")) == result:
            return
        raise ValueError("Output already exists with different content; choose a new filename")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()

