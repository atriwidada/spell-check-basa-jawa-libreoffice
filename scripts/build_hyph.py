#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build hyph_jv_ID.dic from the lexicon.

The Javanese syllable canon is (C)(C)(C)V(C)(C).  We use the maximum-onset
principle: the consonants between two vowels belong to the following syllable
as far as they form a legal onset.  Prenasalised clusters such as mb, nd, nj
and ngg therefore split before the stop (tem-bang, pan-de-lok, pang-ga-wa),
while single consonants and legal clusters stay with the next syllable
(ma-ngan, kra-ton, pa-kar-yan).

The resulting patterns are word-sized TeX patterns with a ``1`` at every
syllable boundary.  Word-sized patterns are deliberately conservative: they
hyphenate the lexicon well and avoid the wild over-breaking that short,
hand-written patterns can cause.

Run from the repository root:
    python3 scripts/build_hyph.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEXICON = ROOT / "data" / "lexicon.tsv"
HYPH = ROOT / "hyph_jv_ID.dic"

VOWELS = set("aeiou")
CONSONANTS = set("bcdfghjklmnpqrstvwxyz")

# Consonant units that behave as a single onset.
DIGRAPHS = {"ng", "ny", "dh", "th", "kh", "sy", "ch", "hy"}

# Two- and three-consonant onsets found in Javanese and common loanwords.
TWO_ONSETS = {
    "bl",
    "br",
    "cl",
    "cr",
    "dr",
    "dw",
    "fl",
    "fr",
    "gl",
    "gr",
    "gw",
    "hl",
    "hr",
    "hy",
    "jl",
    "jr",
    "jw",
    "kl",
    "kr",
    "kw",
    "ml",
    "mr",
    "mw",
    "nl",
    "nr",
    "nw",
    "pl",
    "pr",
    "pw",
    "sl",
    "sr",
    "sw",
    "tl",
    "tr",
    "tw",
    "vl",
    "vr",
    "wl",
    "wr",
    "yl",
    "yr",
}
THREE_ONSETS = {"str", "skr", "spr", "spl", "skl", "skw", "swr", "sdr", "sgr"}

# Vowel pairs that are diphthongs at the end of a word.
FINAL_DIPHTHONGS = {"ai", "au", "oi"}

# Three-letter patterns such as "i1sa" are too short: they match inside
# unrelated words and create breaks such as tu-li-s-an.  Four letters is the
# shortest length that reproduced the lexicon without over-breaking.
MIN_PATTERN_LENGTH = 4


def is_onset(cluster: str) -> bool:
    if not cluster:
        return False
    if len(cluster) == 1:
        return cluster in CONSONANTS
    if cluster in DIGRAPHS:
        return True
    if cluster in TWO_ONSETS:
        return True
    if cluster in THREE_ONSETS:
        return True
    return False


def longest_onset_suffix(cluster: str) -> int:
    """Length of the longest legal onset at the end of ``cluster``."""
    for length in range(min(3, len(cluster)), 0, -1):
        if is_onset(cluster[-length:]):
            return length
    return 1


def syllabify(word: str) -> list[int]:
    """Return the character positions at which ``word`` may be broken."""
    vowels = [index for index, char in enumerate(word) if char in VOWELS]
    if len(vowels) < 2:
        return []

    breaks: set[int] = set()
    for left, right in zip(vowels, vowels[1:]):
        cluster = word[left + 1 : right]
        if not cluster:
            # A final ai/au/oi is a diphthong, not a hiatus.
            if word[left : right + 1] in FINAL_DIPHTHONGS and right == len(word) - 1:
                continue
            breaks.add(right)
            continue

        onset_length = longest_onset_suffix(cluster)
        break_at = right - onset_length
        if break_at <= left:
            break_at = left + 1
        breaks.add(break_at)

    return sorted(breaks)


def pattern_for(word: str, breaks: list[int]) -> str:
    if not breaks:
        return ""
    pieces: list[str] = []
    for index, char in enumerate(word):
        if index in breaks:
            pieces.append("1")
        pieces.append(char)
    return "".join(pieces)


def read_lemmas(path: Path) -> list[str]:
    if not path.exists():
        raise SystemExit(f"missing {path}; run scripts/import_sources.py first")
    lemmas: list[str] = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if reader.fieldnames is None or "lemma" not in reader.fieldnames:
            raise SystemExit(f"{path}: expected a lemma column")
        for row in reader:
            lemma = (row.get("lemma") or "").strip()
            if lemma and "-" not in lemma:
                lemmas.append(lemma)
    return lemmas


def main() -> int:
    lemmas = read_lemmas(LEXICON)
    patterns: dict[str, int] = {}
    for lemma in lemmas:
        breaks = syllabify(lemma)
        pattern = pattern_for(lemma, breaks)
        if pattern and len(pattern.replace("1", "")) >= MIN_PATTERN_LENGTH:
            patterns[pattern] = patterns.get(pattern, 0) + 1

    lines = [
        "UTF-8",
        "LEFTHYPHENMIN 2",
        "RIGHTHYPHENMIN 2",
        *sorted(patterns),
    ]
    HYPH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"wrote {HYPH}: {len(patterns)} patterns from {len(lemmas)} lemmas"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
