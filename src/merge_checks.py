"""Copy the owner's marks from my_checks.json (saved by review.html) into the clauses.

    .venv\\Scripts\\python.exe src\\merge_checks.py my_checks.json

A clause counts as checked only if it was marked "right" and none of it lies past the page edge.
Every run starts again from "unchecked", so the newest file always decides.
"""
import json
import shutil
import sys
from pathlib import Path

from review_page import OUT, stamp


def merge(records, marks):
    """Set checked_by_person on every record. Return (ids marked wrong, ids marked right that cannot be confirmed)."""
    unknown = sorted(set(marks) - {r["id"] for r in records})
    if unknown:
        raise ValueError(f"marks for clauses that do not exist: {unknown}")
    wrong, cut_off = [], []
    for r in records:
        result = marks.get(r["id"], {}).get("result")
        r["checked_by_person"] = result == "right" and not r["off_page"]
        if result == "wrong":
            wrong.append(r["id"])
        elif result == "right" and r["off_page"]:
            cut_off.append(r["id"])
    return wrong, cut_off


def main():
    source, kept = Path(sys.argv[1]), OUT / "my_checks.json"
    marks = json.loads(source.read_text(encoding="utf-8"))
    path = OUT / "clauses.jsonl"
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if f"atbu-review-{stamp(records)}" not in (OUT / "review.html").read_text(encoding="utf-8"):
        sys.exit("The clauses have changed since review.html was made, so these marks may not fit them. Nothing saved.")
    wrong, cut_off = merge(records, marks)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8", newline="\n")
    if source.resolve() != kept.resolve():
        shutil.copyfile(source, kept)
    for kind in ("table", "clause"):
        same = [r for r in records if r["kind"] == kind]
        print(f"{kind}: {sum(r['checked_by_person'] for r in same)} checked of {len(same)}")
    print(f"marked wrong: {[(i, marks[i].get('note', '')) for i in wrong]}")
    print(f"left unchecked because the page is cut off: {cut_off}")


if __name__ == "__main__":
    main()
