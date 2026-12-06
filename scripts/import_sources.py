#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build data/lexicon.tsv from the Bausastra scrape and manual overrides.

Run from the repository root:
    python3 scripts/import_sources.py
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

from morphology import VALID_FLAGS, assign_flags

LEMMA_RE = re.compile(r"^[a-z]+(?:-[a-z]+)*$")
FLAG_RE = re.compile(r"^[A-Z0-9]{2}$")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BAUSASTRA = DATA / "bausastra.tsv"
EXTRA = DATA / "extra_words.txt"
MANUAL = DATA / "manual.tsv"
LEXICON = DATA / "lexicon.tsv"


def read_bausastra(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"missing {path}; run scripts/fetch_sastra.py first")
    result: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = {"lemma", "raw", "sections", "note"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise SystemExit(f"{path}: expected columns {sorted(required)}")
        for row in reader:
            lemma = (row.get("lemma") or "").strip()
            if not lemma:
                continue
            result[lemma] = {
                "raw": (row.get("raw") or "").strip(),
                "sections": (row.get("sections") or "").strip(),
            }
    return result


def read_extra(path: Path) -> set[str]:
    if not path.exists():
        return set()
    result: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        word = line.strip().lower()
        if word and not word.startswith("#"):
            result.add(word)
    return result


def read_manual(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    result: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames is None or "lemma" not in reader.fieldnames:
            raise SystemExit(f"{path}: expected a lemma column")
        for row in reader:
            lemma = (row.get("lemma") or "").strip()
            if not lemma or lemma.startswith("#"):
                continue
            if lemma in result:
                raise SystemExit(f"{path}: duplicate manual lemma {lemma!r}")
            result[lemma] = {
                "flags": (row.get("flags") or "").strip(),
                "notes": (row.get("notes") or "").strip(),
            }
    return result


def validate_lemma(lemma: str, source: str) -> None:
    if not LEMMA_RE.fullmatch(lemma):
        raise SystemExit(f"{source}: invalid lemma {lemma!r}")


def validate_flags(flags: str, lemma: str) -> None:
    if len(flags) % 2:
        raise SystemExit(f"{lemma}: odd-length flag string {flags!r}")
    for offset in range(0, len(flags), 2):
        flag = flags[offset : offset + 2]
        if not FLAG_RE.fullmatch(flag):
            raise SystemExit(f"{lemma}: malformed flag {flag!r}")
        if flag not in VALID_FLAGS:
            raise SystemExit(f"{lemma}: unknown flag {flag!r}")


def main() -> int:
    bausastra = read_bausastra(BAUSASTRA)
    extra = read_extra(EXTRA)
    manual = read_manual(MANUAL)

    vocabulary = set(bausastra) | extra | set(manual)
    for lemma in vocabulary:
        validate_lemma(lemma, "lexicon")
    manual_flags = {lemma: row["flags"] for lemma, row in manual.items()}
    for lemma, flag_string in manual_flags.items():
        validate_flags(flag_string, lemma)
    flags = assign_flags(vocabulary, manual_flags)
    for lemma, flag_string in flags.items():
        validate_flags(flag_string, lemma)

    rows: list[tuple[str, str, str, str]] = []
    for lemma in sorted(vocabulary):
        if lemma in manual:
            source = "manual"
            note = manual[lemma]["notes"]
        elif lemma in extra:
            source = "words.js-fallback"
            note = "form present in the earlier words.js extraction"
        else:
            source = "bausastra"
            entry = bausastra[lemma]
            sections = entry["sections"]
            raw = entry["raw"]
            note = f"Bausastra sections {sections}"
            if raw and raw != lemma:
                note += f"; raw: {raw}"

        rows.append((lemma, flags.get(lemma, ""), source, note))

    # Check for duplicate lemmas (manual + generated should have merged).
    seen: set[str] = set()
    for lemma, _flags, _source, _note in rows:
        if lemma in seen:
            print(f"error: duplicate lemma {lemma!r}", file=sys.stderr)
            return 1
        seen.add(lemma)

    LEXICON.parent.mkdir(parents=True, exist_ok=True)
    with LEXICON.open("w", encoding="utf-8", newline="") as handle:
        handle.write("lemma\tflags\tsource\tnotes\n")
        for lemma, flag_string, source, note in rows:
            handle.write(f"{lemma}\t{flag_string}\t{source}\t{note}\n")

    flagged = sum(1 for _, flag_string, _, _ in rows if flag_string)
    print(f"wrote {LEXICON}: {len(rows)} lemmas ({flagged} with flags)")
    print(f"sources: bausastra={len(bausastra)}, extra={len(extra)}, manual={len(manual)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
