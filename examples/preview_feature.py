"""Preview a new ss01 feature and check shaping without editing the font."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs/mcp"))
from client import Client


def preview(client, font_id):
    available = {tool["name"] for tool in client.tools()}
    required = {"get_feature_context", "preview_feature_edit"}
    if not required <= available:
        raise RuntimeError("Missing tools: " + ", ".join(sorted(required - available)))

    context = client.call("get_feature_context", font_id=font_id, tag="ss01")
    target = context["target"]
    if not target["new"]:
        raise ValueError("This example needs a font without an existing ss01 feature")
    if "target_id" not in target:
        raise ValueError(target.get("read_only", "No editable target was returned"))

    # A target is scoped to the current session and revision. Send only its body.
    return client.call(
        "preview_feature_edit", font_id=font_id, revision=context["revision"],
        edits=[{"target_id": target["target_id"], "text": "  script latn;\n  sub A by A.ss01;\n"}],
        samples=[
            {"glyphs": ["A"], "script": "latn", "expect": {"glyphs": ["A.ss01"]}},
            {"glyphs": ["B"], "script": "latn", "expect": {"unchanged": True}},
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge", required=True)
    parser.add_argument("--font-id", required=True, type=int)
    args = parser.parse_args()
    try:
        with Client(args.bridge) as client:
            print(json.dumps(preview(client, args.font_id), ensure_ascii=False, indent=2))
    except (OSError, RuntimeError, ValueError, EOFError, KeyError) as exc:
        parser.exit(1, f"Preview failed: {exc}\nNo apply or publication was requested.\n")


if __name__ == "__main__":
    main()
