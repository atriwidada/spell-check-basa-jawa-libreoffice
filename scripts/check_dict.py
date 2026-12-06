#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate jv_ID.aff, jv_ID.dic and hyph_jv_ID.dic.

Run from the repository root:
    python3 scripts/check_dict.py

The lookup and corpus checks need spylls.  Without it, the structural checks
still run and the lookup checks are skipped.
"""

from __future__ import annotations

import csv
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AFF = ROOT / "jv_ID.aff"
DIC = ROOT / "jv_ID.dic"
HYPH = ROOT / "hyph_jv_ID.dic"
TESTS = ROOT / "tests"

LEMMA_RE = re.compile(r"^[a-z]+(?:-[a-z]+)*$")
ACCENTED_RE = re.compile(r"^[a-zéê]+(?:-[a-zéê]+)*$")
FLAG_RE = re.compile(r"^[A-Z0-9]{2}$")
HYPH_RE = re.compile(r"^[a-z]+(?:[0-9][a-z]+)*$")
TOKEN_RE = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)*")


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def read_aff() -> set[str]:
    if not AFF.exists():
        fail(f"missing {AFF}")
    lines = [
        line.strip()
        for line in AFF.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if "SET UTF-8" not in lines:
        fail(f"{AFF}: missing SET UTF-8")
    if "FLAG long" not in lines:
        fail(f"{AFF}: missing FLAG long")

    flags: set[str] = set()
    counts: dict[tuple[str, str], list[int]] = {}
    current: tuple[str, str] | None = None
    for line in lines:
        parts = line.split()
        if parts[0] not in ("PFX", "SFX"):
            continue
        if len(parts) < 2:
            fail(f"{AFF}: malformed affix line {line!r}")
        kind, flag = parts[0], parts[1]
        if not FLAG_RE.fullmatch(flag):
            fail(f"{AFF}: flag {flag!r} is not two characters")
        flags.add(flag)
        if len(parts) >= 4 and parts[2] in ("Y", "N"):
            try:
                declared = int(parts[3])
            except ValueError:
                fail(f"{AFF}: bad rule count in {line!r}")
            if (kind, flag) in counts:
                fail(f"{AFF}: duplicate {kind} header for {flag}")
            counts[(kind, flag)] = [declared, 0]
            current = (kind, flag)
        else:
            if current != (kind, flag):
                fail(f"{AFF}: rule without a matching header: {line!r}")
            counts[current][1] += 1

    for (kind, flag), (declared, actual) in counts.items():
        if declared != actual:
            fail(
                f"{AFF}: {kind} {flag} declares {declared} rules "
                f"but has {actual}"
            )
    if not flags:
        fail(f"{AFF}: no affix flags found")
    return flags


def read_dic(aff_flags: set[str]) -> list[tuple[str, str]]:
    if not DIC.exists():
        fail(f"missing {DIC}")
    lines = DIC.read_text(encoding="utf-8").splitlines()
    if not lines:
        fail(f"{DIC}: empty file")
    try:
        declared = int(lines[0])
    except ValueError:
        fail(f"{DIC}: first line is not a count: {lines[0]!r}")

    entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in lines[1:]:
        if not line:
            fail(f"{DIC}: blank entry")
        if "/" in line:
            lemma, flags = line.split("/", 1)
        else:
            lemma, flags = line, ""
        if not LEMMA_RE.fullmatch(lemma):
            fail(f"{DIC}: invalid lemma {lemma!r}")
        if lemma in seen:
            fail(f"{DIC}: duplicate lemma {lemma!r}")
        seen.add(lemma)
        if len(flags) % 2:
            fail(f"{DIC}: odd flag string for {lemma!r}")
        for offset in range(0, len(flags), 2):
            flag = flags[offset : offset + 2]
            if not FLAG_RE.fullmatch(flag):
                fail(f"{DIC}: malformed flag {flag!r} for {lemma!r}")
            if flag not in aff_flags:
                fail(f"{DIC}: flag {flag!r} for {lemma!r} has no affix rule")
        if "-" in lemma and flags:
            fail(f"{DIC}: hyphenated lemma {lemma!r} must not have flags")
        entries.append((lemma, flags))

    if declared != len(entries):
        fail(f"{DIC}: declares {declared} entries but has {len(entries)}")
    if entries != sorted(entries):
        fail(f"{DIC}: entries are not sorted")
    return entries


def read_hyph() -> dict[str, list[list[tuple[int, int]]]]:
    if not HYPH.exists():
        fail(f"missing {HYPH}")
    lines = HYPH.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "UTF-8":
        fail(f"{HYPH}: first line must be UTF-8")
    patterns: dict[str, list[list[tuple[int, int]]]] = defaultdict(list)
    seen: set[str] = set()
    directives = {
        "LEFTHYPHENMIN",
        "RIGHTHYPHENMIN",
        "COMPOUNDLEFTHYPHENMIN",
        "COMPOUNDRIGHTHYPHENMIN",
    }
    for line in lines[1:]:
        if not line or line.startswith("%"):
            continue
        parts = line.split()
        if len(parts) == 2 and parts[0] in directives and parts[1].isdigit():
            continue
        if line in seen:
            fail(f"{HYPH}: duplicate pattern {line!r}")
        seen.add(line)
        if not HYPH_RE.fullmatch(line):
            fail(f"{HYPH}: malformed pattern {line!r}")
        letters = re.sub(r"\d", "", line)
        digits: list[tuple[int, int]] = []
        position = 0
        for char in line:
            if char.isdigit():
                digits.append((position, int(char)))
            else:
                position += 1
        patterns[letters].append(digits)
    if not patterns:
        fail(f"{HYPH}: no patterns")
    return patterns


def hyphenate(
    word: str,
    patterns: dict[str, list[list[tuple[int, int]]]],
    max_length: int,
) -> set[int]:
    values = [0] * (len(word) + 1)
    for start in range(len(word)):
        for end in range(start + 2, min(len(word), start + max_length) + 1):
            letters = word[start:end]
            if letters not in patterns:
                continue
            for digits in patterns[letters]:
                for offset, value in digits:
                    position = start + offset
                    if 0 <= position <= len(word):
                        values[position] = max(values[position], value)
    return {
        position
        for position, value in enumerate(values)
        if value % 2 == 1 and 2 <= position <= len(word) - 2
    }


def read_words(path: Path) -> list[str]:
    if not path.exists():
        fail(f"missing {path}")
    words: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        word = line.strip()
        if word and not word.startswith("#"):
            words.append(word)
    return words


def check_accents(entries: list[tuple[str, str]]) -> None:
    """Validate the optional data/accents.tsv generated from Bausastra."""
    path = ROOT / "data" / "accents.tsv"
    if not path.exists():
        return

    lemmas = {lemma for lemma, _flags in entries}
    seen: set[str] = set()
    accented_by_lemma: dict[str, str] = {}
    rows = 0
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = {"lemma", "accented", "alternatives", "source", "notes"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            fail(f"{path}: expected columns {sorted(required)}")
        for row in reader:
            lemma = (row.get("lemma") or "").strip()
            accented = (row.get("accented") or "").strip()
            if not LEMMA_RE.fullmatch(lemma):
                fail(f"{path}: invalid lemma {lemma!r}")
            if lemma in seen:
                fail(f"{path}: duplicate lemma {lemma!r}")
            seen.add(lemma)
            if not ACCENTED_RE.fullmatch(accented):
                fail(f"{path}: invalid accented form {accented!r}")
            if accented.replace("é", "e").replace("ê", "e") != lemma:
                fail(f"{path}: {accented!r} does not fold to {lemma!r}")
            if lemma not in lemmas:
                fail(f"{path}: lemma {lemma!r} is not in jv_ID.dic")
            for alternative in (row.get("alternatives") or "").split("|"):
                alternative = alternative.strip()
                if not alternative:
                    continue
                if not ACCENTED_RE.fullmatch(alternative):
                    fail(f"{path}: invalid alternative {alternative!r}")
                if alternative.replace("é", "e").replace("ê", "e") != lemma:
                    fail(
                        f"{path}: alternative {alternative!r} "
                        f"does not fold to {lemma!r}"
                    )
            accented_by_lemma[lemma] = accented
            rows += 1

    expect_path = TESTS / "accents_expect.txt"
    expectations = 0
    if expect_path.exists():
        for line in expect_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                fail(f"{expect_path}: expected lemma=accented, got {line!r}")
            lemma, expected = line.split("=", 1)
            actual = accented_by_lemma.get(lemma)
            if actual != expected:
                fail(
                    f"{expect_path}: {lemma} is {actual!r}, "
                    f"expected {expected!r}"
                )
            expectations += 1
    print(f"accents: {rows} lemmas validated, {expectations} expectations")


def check_lookup(entries: list[tuple[str, str]]) -> None:
    try:
        from spylls.hunspell import Dictionary
    except ImportError:
        print("spylls not installed: skipping lookup and corpus checks")
        return

    dictionary = Dictionary.from_files(str(ROOT / "jv_ID"))

    for lemma, _flags in entries:
        if not dictionary.lookup(lemma):
            fail(f"dictionary lemma is not accepted: {lemma}")

    for word in read_words(TESTS / "accept.txt"):
        if not dictionary.lookup(word):
            fail(f"expected accept: {word}")

    for word in read_words(TESTS / "reject.txt"):
        if dictionary.lookup(word):
            fail(f"expected reject: {word}")

    corpus = (TESTS / "corpus_sample.txt").read_text(encoding="utf-8")
    tokens = [token.lower() for token in TOKEN_RE.findall(corpus)]
    if not tokens:
        fail("corpus sample contains no tokens")
    missing = sorted({token for token in tokens if not dictionary.lookup(token)})
    coverage = 1 - len([token for token in tokens if not dictionary.lookup(token)]) / len(
        tokens
    )
    threshold = float(os.environ.get("MIN_COVERAGE", "0.90"))
    print(
        f"corpus coverage: {coverage:.1%} "
        f"({len(tokens)} tokens, threshold {threshold:.0%})"
    )
    if missing:
        print("uncovered tokens: " + ", ".join(missing))
    if coverage < threshold:
        fail(f"corpus coverage {coverage:.1%} is below {threshold:.0%}")


def check_hyphenation(
    patterns: dict[str, list[list[tuple[int, int]]]],
) -> None:
    path = TESTS / "hyph_expect.txt"
    if not path.exists():
        fail(f"missing {path}")
    max_length = max(len(letters) for letters in patterns)
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            fail(f"{path}: expected word=hy-phen-ation, got {line!r}")
        word, expected = line.split("=", 1)
        breaks = hyphenate(word, patterns, max_length)
        actual = "".join(
            ("-" if index in breaks else "") + char for index, char in enumerate(word)
        )
        if actual != expected:
            fail(f"{path}: {word} hyphenates as {actual!r}, expected {expected!r}")


def main() -> int:
    aff_flags = read_aff()
    entries = read_dic(aff_flags)
    patterns = read_hyph()
    check_accents(entries)
    check_hyphenation(patterns)
    check_lookup(entries)

    flagged = sum(1 for _lemma, flags in entries if flags)
    hyphenated = sum(1 for lemma, _flags in entries if "-" in lemma)
    print(
        f"ok: {len(entries)} entries ({flagged} flagged, {hyphenated} hyphenated), "
        f"{len(aff_flags)} affix flags, {sum(len(v) for v in patterns.values())} "
        f"hyphenation patterns"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
