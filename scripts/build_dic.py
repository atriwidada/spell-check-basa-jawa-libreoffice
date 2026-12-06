#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build jv_ID.dic from data/lexicon.tsv.

Run from the repository root:
    python3 scripts/build_dic.py
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

from morphology import VALID_FLAGS

ROOT = Path(__file__).resolve().parent.parent
LEXICON = ROOT / "data" / "lexicon.tsv"
DIC = ROOT / "jv_ID.dic"

LEMMA_RE = re.compile(r"^[a-z]+(?:-[a-z]+)*$")
FLAG_RE = re.compile(r"^[A-Z0-9]{2}$")


def read_lexicon(path: Path) -> list[tuple[str, str]]:
    if not path.exists():
        raise SystemExit(f"missing {path}; run scripts/import_sources.py first")
    entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames is None or not {"lemma", "flags"}.issubset(
            reader.fieldnames
        ):
            raise SystemExit(f"{path}: expected lemma and flags columns")
        for row in reader:
            lemma = (row.get("lemma") or "").strip()
            flags = (row.get("flags") or "").strip()
            if not lemma:
                continue
            if not LEMMA_RE.fullmatch(lemma):
                raise SystemExit(f"{path}: invalid lemma {lemma!r}")
            if lemma in seen:
                raise SystemExit(f"{path}: duplicate lemma {lemma!r}")
            seen.add(lemma)
            if len(flags) % 2:
                raise SystemExit(f"{lemma}: odd-length flag string {flags!r}")
            for offset in range(0, len(flags), 2):
                flag = flags[offset : offset + 2]
                if not FLAG_RE.fullmatch(flag) or flag not in VALID_FLAGS:
                    raise SystemExit(f"{lemma}: unknown flag {flag!r}")
            entries.append((lemma, flags))
    return entries


def main() -> int:
    entries = read_lexicon(LEXICON)
    entries.sort(key=lambda item: item[0])

    lines = [str(len(entries))]
    for lemma, flags in entries:
        lines.append(f"{lemma}/{flags}" if flags else lemma)

    DIC.write_text("\n".join(lines) + "\n", encoding="utf-8")
    flagged = sum(1 for _lemma, flags in entries if flags)
    hyphenated = sum(1 for lemma, _flags in entries if "-" in lemma)
    print(
        f"wrote {DIC}: {len(entries)} entries "
        f"({flagged} with flags, {hyphenated} hyphenated)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
