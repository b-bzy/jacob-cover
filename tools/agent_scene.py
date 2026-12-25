#!/usr/bin/env python3
"""Match product names in a UTF-8 script against the bundled logo library."""
import argparse
import json
import re
from pathlib import Path

from match_logos import LOGOS, match


def products(text):
    hits = match([text], limit=len(LOGOS))
    names = {h["name"] for h in hits}
    # Drop aliases nested in longer product names unless independently mentioned.
    for brand, longer, pattern in [
        ("Claude", "Claude Code", r"claude[\s-]*code"),
        ("GitHub", "GitHub Copilot", r"github\s+copilot"),
    ]:
        if longer in names and brand not in {h["name"] for h in match(
                [re.sub(pattern, "", text, flags=re.I)], limit=len(LOGOS))}:
            hits = [h for h in hits if h["name"] != brand]
    return hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path, help="UTF-8 Markdown or plain text")
    args = parser.parse_args()
    try:
        text = args.script.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        parser.error(str(error))
    print(json.dumps({"products": products(text)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
