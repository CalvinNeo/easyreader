"""Generate one comparison sheet per nuance group with the image model.

Each sheet is a 3x2 grid of small panels captioned with the six words that
carry the group. Sheets are requested six at a time; a sheet that already
exists on disk is skipped. Receipts are kept next to the requests so that
every file can be traced back to its Drive node.
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOTR = HERE.parent
DATA = LOTR / "data" / "nuance.json"
OUT = LOTR / "app" / "img" / "nuance"
WORK = HERE / "nuance"
STYLE = ("pen-and-ink and watercolour panels on warm cream paper, in the manner of a classic "
         "English storybook, with muted earth tones and soft shadows")
PLACES = ["Top left", "Top middle", "Top right", "Bottom left", "Bottom middle", "Bottom right"]
BATCH = 6


def describe(group: dict, word: str) -> str:
    show = (group.get("show") or {}).get(word)
    if show:
        return show
    text = group["w"][word].split(";")[0].strip()
    return text[3:] if text.startswith("to ") else text


def prompt(group: dict) -> str:
    parts = ['%s: %s, caption "%s".' % (PLACES[i], describe(group, w), w.upper())
             for i, w in enumerate(group["panel"])]
    head = "Make a 3x2 grid of six small " + STYLE + ". "
    if group.get("same", True):
        head += ("Every panel shows %s, in a different manner, and each panel is captioned "
                 "underneath in neat hand-lettered small capitals with a single word. "
                 % group["subject"])
        tail = (" Keep the figure identical in every panel; only what is described changes. "
                "No other text anywhere.")
    else:
        head += ("Each panel shows one thing, chosen so that the meaning of its caption is plain, "
                 "and each panel is captioned underneath in neat hand-lettered small capitals "
                 "with a single word. ")
        tail = " No other text anywhere."
    return head + " ".join(parts) + tail


def call(args: list) -> dict:
    out = subprocess.run(["mcode-tools"] + args, capture_output=True, text=True, cwd=str(LOTR.parent))
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or out.stdout.strip())
    return json.loads(out.stdout)


def main() -> int:
    only = set(sys.argv[1:])
    groups = json.loads(DATA.read_text(encoding="utf-8"))["groups"]
    if only:
        groups = [g for g in groups if g["id"] in only]
    OUT.mkdir(parents=True, exist_ok=True)
    (WORK / "requests").mkdir(parents=True, exist_ok=True)
    (WORK / "receipts").mkdir(parents=True, exist_ok=True)
    todo = [g for g in groups if not (OUT / (g["id"] + ".jpg")).exists()]
    print("groups: %d, to generate: %d" % (len(groups), len(todo)))
    failed = []
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        tag = "batch-%02d" % (start // BATCH + 1)
        req = {"requests": [
            {"prompt": prompt(g), "aspect_ratio": "3:2", "area": "1K",
             "output_file": "nuance-" + g["id"]} for g in batch]}
        req_path = WORK / "requests" / (tag + ".json")
        req_path.write_text(json.dumps(req, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            receipt = call(["connector", "call", "connector__matrix__generate_image",
                            "--args-file", str(req_path)])
        except Exception as exc:  # noqa: BLE001 - report and stop on any tool failure
            print("STOP %s: %s" % (tag, exc))
            return 2
        (WORK / "receipts" / (tag + ".json")).write_text(
            json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
        for item in receipt.get("success_items", []):
            node, name = item["node_id"], item["file_name"]
            gid = name.rsplit(".", 1)[0].replace("nuance-", "")
            url = call(["get_asset_url", node])["download_url"]
            urllib.request.urlretrieve(url, OUT / (gid + ".jpg"))
            print("saved %s (%s, node %s)" % (gid, name, node))
        for item in receipt.get("failed_items", []):
            print("FAILED", item)
            failed.append(item)
        if receipt.get("total_failed"):
            print("batch %s had %d failures" % (tag, receipt["total_failed"]))
    print("done, failures: %d" % len(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
