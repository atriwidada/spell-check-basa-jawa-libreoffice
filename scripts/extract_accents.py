#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build data/accents.tsv from the cached Bausastra headwords.

The Bausastra marks pepet with ``ê`` and taling with ``è``/``é``; a plain
``e`` is also taling.  The spellcheck dictionary deliberately folds these
marks to plain ``e``, but a transliteration/game layer needs to know which
reading to render.

This script keeps the marks and writes one chosen reading per lemma, plus
any alternatives found in the source.  It uses the same cached pages as
``fetch_sastra.py``, so no extra network access is needed.

Run from the repository root:
    python3 scripts/extract_accents.py
    python3 scripts/extract_accents.py --check wewe
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from fetch_sastra import parse_accented_pages

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "accents.tsv"

LEMMA_RE = re.compile(r"^[a-z]+(?:-[a-z]+)*$")
ACCENTED_RE = re.compile(r"^[a-zéê]+(?:-[a-zéê]+)*$")


def reading_key(item: tuple[str, int]) -> tuple[bool, int, int, int, str]:
    """Rank readings: taling wins, then the more taling the better.

    The Bausastra sometimes gives more than one reading for a headword.  We
    follow the same heuristic as the game data: prefer a reading that uses
    taling (é); if several do, prefer the one with the largest taling-minus-
    pepet score.  Frequency and lexicographic order only break ties.
    """
    accented, count = item
    taling = accented.count("é")
    pepet = accented.count("ê")
    return (taling > 0, taling - pepet, taling, count, accented)


def build_rows() -> tuple[list[tuple[str, str, str, str, str]], dict[str, Counter[str]]]:
    readings: dict[str, Counter[str]] = defaultdict(Counter)
    raw_by: dict[str, set[str]] = defaultdict(set)
    sections: dict[str, set[str]] = defaultdict(set)

    for lemma, accented, raw, section in parse_accented_pages():
        if not LEMMA_RE.fullmatch(lemma) or not ACCENTED_RE.fullmatch(accented):
            continue
        readings[lemma][accented] += 1
        raw_by[lemma].add(raw)
        sections[lemma].add(section)

    rows: list[tuple[str, str, str, str, str]] = []
    for lemma in sorted(readings):
        ordered = sorted(readings[lemma].items(), key=reading_key, reverse=True)
        primary = ordered[0][0]
        if primary == lemma:
            continue
        alternatives = [accented for accented, _count in ordered[1:]]
        notes = []
        if sections[lemma]:
            notes.append("sections " + ",".join(sorted(sections[lemma])))
        if raw_by[lemma]:
            notes.append("raw: " + " | ".join(sorted(raw_by[lemma])))
        rows.append(
            (
                lemma,
                primary,
                "|".join(alternatives),
                "bausastra",
                "; ".join(notes),
            )
        )
    return rows, readings


def write_rows(rows: list[tuple[str, str, str, str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["lemma", "accented", "alternatives", "source", "notes"])
        writer.writerows(rows)
    print(f"wrote {path}: {len(rows)} accented lemmas")


def check_word(word: str, readings: dict[str, Counter[str]]) -> None:
    word = word.strip().lower()
    if not word:
        return
    counter = readings.get(word)
    if not counter:
        print(f"{word!r}: no Bausastra reading")
        return
    ordered = sorted(counter.items(), key=reading_key, reverse=True)
    print(f"{word!r}:")
    for accented, count in ordered:
        print(f"  {accented}  ({count})")
    print(f"  -> {ordered[0][0]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", help="print the readings for one lemma")
    parser.add_argument(
        "--out",
        type=Path,
        default=OUT,
        help=f"output TSV (default: {OUT})",
    )
    parser.add_argument(
        "--json",
        type=Path,
        help="also write a simple {lemma: accented} JSON file",
    )
    args = parser.parse_args()

    rows, readings = build_rows()
    write_rows(rows, args.out)

    if args.json:
        payload = {
            "meta": {
                "generator": "scripts/extract_accents.py",
                "source": (
                    "Bausastra Jawa, Poerwadarminta, 1939, via sastra.org; "
                    "taling/pepet marks preserved"
                ),
                "convention": (
                    "ê = pepet; è/é/plain e = taling; output uses ê and é"
                ),
                "rule": (
                    "prefer taling; then the largest taling-minus-pepet "
                    "score; then frequency; then lexicographic order"
                ),
            },
            "accents": {lemma: accented for lemma, accented, *_ in rows},
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {args.json}: {len(payload['accents'])} entries")

    multi = sum(1 for _lemma, _acc, alt, _src, _notes in rows if alt)
    print(
        f"lemmas with a reading: {len(readings):,}; "
        f"accented output: {len(rows):,}; "
        f"with alternatives: {multi:,}"
    )

    if args.check:
        check_word(args.check, readings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
