#!/usr/bin/env python3

import re
import sys
from pathlib import Path
from urllib.parse import unquote


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def find_documentation_files() -> list[Path]:
    return sorted((REPOSITORY_ROOT / "docs").glob("**/*.md"))


def validate_file(document: Path) -> list[str]:
    errors: list[str] = []
    text = document.read_text(encoding="utf-8")

    for line_number, line in enumerate(text.splitlines(), start=1):
        if line.endswith((" ", "\t")):
            errors.append(f"{document}:{line_number}: trailing whitespace")

    for match in LINK_PATTERN.finditer(text):
        target = match.group(1).strip()
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue

        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1]

        target_path = unquote(target.split("#", 1)[0])
        if not target_path:
            continue

        resolved = (document.parent / target_path).resolve()
        if not resolved.exists():
            line_number = text.count("\n", 0, match.start()) + 1
            relative_path = document.relative_to(REPOSITORY_ROOT)
            errors.append(
                f"{relative_path}:{line_number}: broken local link: {target}"
            )

    return errors


def main() -> int:
    errors: list[str] = []
    documents = find_documentation_files()

    if not documents:
        print("No Markdown documentation files found.", file=sys.stderr)
        return 1

    for document in documents:
        errors.extend(validate_file(document))

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1

    print(f"Validated {len(documents)} Markdown files and their local links.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
