#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Javanese affix inventory and corpus-assisted flag assignment.

The functions here do two things:

1. ``analyse_word`` reverses the common Javanese affixes.  If a word can be
   decomposed into a known root plus an affix, the root gets the corresponding
   Hunspell flag.  This is how the dictionary learns that ``mangan`` is the
   N- form of ``pangan``, or that ``tulisan`` is the -an form of ``tulis``.
2. ``assign_flags`` gives every content word a productive default flag set and
   then adds the flags observed by the analyser.  The defaults are deliberately
   broad: a spellchecker that misses common inflections is more frustrating
   than one that accepts a few overgenerated forms.

The affix flag names are two characters because ``jv_ID.aff`` uses
``FLAG long``.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterable

# ---------------------------------------------------------------------------
# Affix inventory
# ---------------------------------------------------------------------------

# Prefixes without nasal allomorphs.  N- and paN- are handled separately in
# the analyser because their surface forms depend on the root's first letter.
SIMPLE_PREFIXES = [
    ("kuma", "KU"),
    ("pra", "PR"),
    ("tak", "T0"),
    ("kok", "K0"),
    ("di", "D0"),
    ("ka", "KA"),
    ("ke", "KE"),
    ("sa", "SA"),
    ("pa", "PA"),
    ("pi", "PI"),
    ("ma", "MA"),
    ("ta", "TA"),
    ("a", "A0"),
]

# Suffixes, longest first.  ASCII only: the source diacritics have already
# been folded to plain e.
SUFFIXES = [
    ("ipun", "SE"),
    ("ning", "SF"),
    ("aken", "S2"),
    ("ake", "S1"),
    ("ane", "S7"),
    ("ana", "S9"),
    ("an", "S4"),
    ("en", "S5"),
    ("ne", "S6"),
    ("na", "S8"),
    ("ku", "SC"),
    ("mu", "SD"),
    ("e", "S6"),
    ("i", "S0"),
    ("a", "S3"),
]

# Flags that are safe and productive for almost every content word.
CORE_FLAGS = [
    "N0",
    "D0",
    "T0",
    "K0",
    "S0",
    "S1",
    "S2",
    "S3",
    "S4",
    "S5",
    "S6",
    "S7",
    "SC",
    "SD",
    "SE",
    "SF",
]

# Nominal/adjectival derivations that are common but not universal.
EXTENDED_FLAGS = [
    "KA",
    "KE",
    "SA",
    "PA",
    "PN",
]

# Literary, archaic, dialectal, or less frequent affixes.  They are assigned
# to roots where the corpus shows them.
RARE_FLAGS = [
    "PI",
    "PR",
    "A0",
    "MA",
    "TA",
    "KU",
    "S8",
    "S9",
]

DEFAULT_FLAGS = CORE_FLAGS + EXTENDED_FLAGS

# Every flag that has a matching rule in jv_ID.aff.
VALID_FLAGS = (
    {flag for _surface, flag in SIMPLE_PREFIXES}
    | {flag for _surface, flag in SUFFIXES}
    | {"N0", "N1", "PN"}
    | set(CORE_FLAGS)
    | set(EXTENDED_FLAGS)
    | set(RARE_FLAGS)
)

# Function words normally do not take derivational affixes.  Possessive
# suffixes are also skipped for them, because forms such as "lane" are noise.
STOPWORDS = {
    "aku",
    "aja",
    "akeh",
    "amarga",
    "ana",
    "apa",
    "ayo",
    "bae",
    "bengi",
    "biyen",
    "dadi",
    "dalan",
    "dalu",
    "deui",
    "dhewe",
    "dheweke",
    "dudu",
    "durung",
    "emben",
    "endi",
    "enjing",
    "esuk",
    "gene",
    "iki",
    "iku",
    "ing",
    "isih",
    "iya",
    "kae",
    "kana",
    "kang",
    "kanggo",
    "kapan",
    "karo",
    "kaya",
    "kene",
    "kepiye",
    "kita",
    "kok",
    "komo",
    "kono",
    "kowe",
    "kula",
    "kuwi",
    "lagi",
    "lan",
    "lah",
    "lho",
    "mah",
    "mangga",
    "maneh",
    "matur",
    "maturnuwun",
    "menika",
    "mengko",
    "menyang",
    "mrana",
    "mrono",
    "mung",
    "naha",
    "nanging",
    "ngana",
    "ngapa",
    "ngene",
    "ngono",
    "nika",
    "niki",
    "niku",
    "nuwun",
    "oge",
    "ora",
    "panjenengan",
    "piye",
    "pira",
    "punika",
    "sabab",
    "saiki",
    "saka",
    "sampeyan",
    "sapa",
    "sangkan",
    "semana",
    "semene",
    "semono",
    "seprana",
    "seprene",
    "sesuk",
    "sing",
    "sore",
    "sugeng",
    "sumangga",
    "supaya",
    "ta",
    "tapi",
    "teh",
    "uga",
    "utawa",
    "wae",
    "wayah",
    "wingi",
    "wis",
    "wus",
    "ya",
    "yaiku",
    "yakuwi",
}


# ---------------------------------------------------------------------------
# Reverse analysis
# ---------------------------------------------------------------------------


def _pref_candidates(word: str) -> list[tuple[str, str]]:
    """Return possible (root, prefix-flag) pairs for ``word``."""
    out: list[tuple[str, str]] = []

    for surface, flag in SIMPLE_PREFIXES:
        if word.startswith(surface) and len(word) > len(surface) + 1:
            out.append((word[len(surface) :], flag))

    # N- allomorphs.  These are the inverse of the rules in jv_ID.aff.
    if word.startswith("mb") and len(word) > 2:
        out.append((word[1:], "N0"))  # mbawa -> bawa
    if word.startswith("nd") and len(word) > 2:
        out.append((word[1:], "N0"))  # ndelok -> delok
    if word.startswith("nj") and len(word) > 2:
        out.append((word[1:], "N0"))  # njupuk -> jupuk
    if word.startswith("ngg") and len(word) > 3:
        out.append((word[2:], "N0"))  # nggawa -> gawa
    if word.startswith("ny") and len(word) > 2:
        out.append(("s" + word[2:], "N0"))  # nyapu -> sapu
        out.append(("c" + word[2:], "N0"))  # nyekel -> cekel
    if word.startswith("ng") and len(word) > 2:
        for initial in "khrly":
            out.append((initial + word[2:], "N0"))
        out.append((word[2:], "N0"))  # ngomong -> omong
    if word.startswith("nge") and len(word) > 3:
        root = word[3:]
        if is_monosyllabic(root):  # ngebor -> bor
            out.append((root, "N1"))
    if word.startswith("m") and len(word) > 1:
        for initial in "pfw":
            out.append((initial + word[1:], "N0"))
    if word.startswith("n") and len(word) > 1:
        out.append(("t" + word[1:], "N0"))

    # paN- allomorphs.
    if word.startswith("pam") and len(word) > 3:
        for initial in "pfw":
            out.append((initial + word[3:], "PN"))
        out.append((word[3:], "PN"))  # pamburu -> buru
    if word.startswith("pan") and len(word) > 3:
        out.append(("t" + word[3:], "PN"))  # panulis -> tulis
        out.append((word[3:], "PN"))  # pandelok -> delok
    if word.startswith("pany") and len(word) > 4:
        out.append(("s" + word[4:], "PN"))  # panyapu -> sapu
        out.append(("c" + word[4:], "PN"))  # panyekel -> cekel
    if word.startswith("panj") and len(word) > 4:
        out.append((word[4:], "PN"))  # panjupuk -> jupuk
    if word.startswith("pang") and len(word) > 4:
        for initial in "kh":
            out.append((initial + word[4:], "PN"))
        out.append((word[4:], "PN"))  # panggawa -> gawa

    # Remove duplicates while preserving order.
    seen: set[tuple[str, str]] = set()
    result: list[tuple[str, str]] = []
    for root, flag in out:
        if len(root) < 2 or (root, flag) in seen:
            continue
        seen.add((root, flag))
        result.append((root, flag))
    return result


def _suff_candidates(word: str) -> list[tuple[str, str]]:
    """Return possible (root, suffix-flag) pairs for ``word``."""
    out: list[tuple[str, str]] = []

    for surface, flag in SUFFIXES:
        if word.endswith(surface) and len(word) > len(surface) + 1:
            out.append((word[: -len(surface)], flag))

    # Allomorphic suffixes.
    if word.endswith("ni") and len(word) > 2:
        out.append((word[:-2], "S0"))  # gawani -> gawa
    if word.endswith("eni") and len(word) > 3:
        out.append((word[:-3] + "i", "S0"))  # baleni -> bali
        out.append((word[:-3] + "e", "S0"))  # gaweni -> gawe
    if word.endswith("oni") and len(word) > 3:
        out.append((word[:-3] + "u", "S0"))  # tukoni -> tuku
        out.append((word[:-3] + "o", "S0"))

    if word.endswith("kake") and len(word) > 4:
        out.append((word[:-4], "S1"))  # gawakake -> gawa
    if word.endswith("ekake") and len(word) > 5:
        out.append((word[:-5] + "i", "S1"))  # balekake -> bali
        out.append((word[:-5] + "e", "S1"))  # gawekake -> gawe
    if word.endswith("okake") and len(word) > 5:
        out.append((word[:-5] + "u", "S1"))  # tukokake -> tuku
        out.append((word[:-5] + "o", "S1"))

    if word.endswith("kaken") and len(word) > 5:
        out.append((word[:-5], "S2"))  # gawakaken -> gawa
    if word.endswith("ekaken") and len(word) > 6:
        out.append((word[:-6] + "i", "S2"))  # balekaken -> bali
        out.append((word[:-6] + "e", "S2"))  # gawekaken -> gawe
    if word.endswith("okaken") and len(word) > 6:
        out.append((word[:-6] + "u", "S2"))  # tukokaken -> tuku
        out.append((word[:-6] + "o", "S2"))

    if word.endswith("nen") and len(word) > 3:
        out.append((word[:-3], "S5"))  # gawanen -> gawa
    if word.endswith("inen") and len(word) > 4:
        out.append((word[:-4] + "i", "S5"))  # balinen -> bali
    if word.endswith("onen") and len(word) > 4:
        out.append((word[:-4] + "u", "S5"))  # tukonen -> tuku

    # -an allomorphs: gawan -> gawa, balen -> bali, tukon -> tuku.
    if word.endswith("an") and len(word) > 3:
        out.append((word[:-2], "S4"))  # tanduran -> tandur
        out.append((word[:-1], "S4"))  # gawan -> gawa
    if word.endswith("en") and len(word) > 3:
        out.append((word[:-2] + "i", "S4"))  # balen -> bali
        out.append((word[:-2] + "e", "S4"))  # gawen -> gawe
    if word.endswith("on") and len(word) > 3:
        out.append((word[:-2] + "u", "S4"))  # tukon -> tuku
        out.append((word[:-2] + "o", "S4"))  # gadon -> gado

    seen: set[tuple[str, str]] = set()
    result: list[tuple[str, str]] = []
    for root, flag in out:
        if len(root) < 2 or (root, flag) in seen:
            continue
        seen.add((root, flag))
        result.append((root, flag))
    return result


def analyse_word(word: str, vocabulary: set[str]) -> dict[str, set[str]]:
    """Return ``{root: {flags}}`` for the affixes observed in ``word``."""
    found: dict[str, set[str]] = defaultdict(set)

    # Prefix + root (and prefix + suffixed root).
    for root, flag in _pref_candidates(word):
        if root in vocabulary:
            found[root].add(flag)
            for inner, suffix_flag in _suff_candidates(root):
                if inner in vocabulary:
                    found[inner].add(flag)
                    found[inner].add(suffix_flag)

    # Root + suffix.
    for root, flag in _suff_candidates(word):
        if root in vocabulary:
            found[root].add(flag)

    return found


# ---------------------------------------------------------------------------
# Flag assignment
# ---------------------------------------------------------------------------


def is_monosyllabic(word: str) -> bool:
    """Heuristic: one vowel group means one syllable for N- purposes."""
    return len(re.findall(r"[aeiou]+", word)) <= 1


def _is_content_word(word: str) -> bool:
    if word in STOPWORDS:
        return False
    if len(word) < 3:
        return False
    if "-" in word:
        return False
    if not word.isascii():
        return False
    return True


def assign_flags(
    lemmas: Iterable[str],
    manual: dict[str, str] | None = None,
) -> dict[str, str]:
    """Assign Hunspell flags to every lemma.

    ``manual`` maps a lemma to a flag string and takes precedence over the
    automatically assigned flags.
    """
    vocabulary = set(lemmas)
    observed: dict[str, set[str]] = defaultdict(set)

    for word in vocabulary:
        if not _is_content_word(word):
            continue
        for root, flags in analyse_word(word, vocabulary).items():
            if _is_content_word(root):
                observed[root].update(flags)

    result: dict[str, str] = {}
    for word in vocabulary:
        if not _is_content_word(word):
            result[word] = ""
            continue

        flags: set[str] = set(DEFAULT_FLAGS)
        flags.update(observed.get(word, set()))

        # N- monosyllabic roots use nge-, not the regular allomorphs.
        if "N0" in flags and is_monosyllabic(word):
            flags.discard("N0")
            flags.add("N1")

        result[word] = "".join(sorted(flags))

    if manual:
        for word, flag_string in manual.items():
            result[word] = flag_string

    return result
