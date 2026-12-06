#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fetch and parse the Bausastra Jawa (Poerwadarminta, 1939) headwords.

The 28 sastra.org pages are the source of truth for the word list.  This
script caches the HTML in ``data/raw/`` and writes ``data/bausastra.tsv``
with one row per normalised single-token word form.

Usage:
    python3 scripts/fetch_sastra.py            # fetch + parse
    python3 scripts/fetch_sastra.py --parse    # parse cached pages only
    python3 scripts/fetch_sastra.py --no-archive

The parser deliberately keeps only word forms.  Definitions are not copied.
"""

from __future__ import annotations

import argparse
import gzip
import html
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_TSV = ROOT / "data" / "bausastra.tsv"

# The 28 sections, in the dictionary's Javanese-alphabet order.
SECTIONS = [
    ("01", "a", "781-bausastra-jawa-poerwadarminta-1939-75-bagian-01-a"),
    ("02", "b", "782-bausastra-jawa-poerwadarminta-1939-75-bagian-02-b"),
    ("03", "kh", "783-bausastra-jawa-poerwadarminta-1939-75-bagian-03-kh"),
    ("04", "d", "784-bausastra-jawa-poerwadarminta-1939-75-bagian-04-d"),
    ("05", "j", "785-bausastra-jawa-poerwadarminta-1939-75-bagian-05-j"),
    ("06", "dh", "786-bausastra-jawa-poerwadarminta-1939-75-bagian-06-dh"),
    ("07", "e", "787-bausastra-jawa-poerwadarminta-1939-75-bagian-07-e"),
    ("08", "e", "788-bausastra-jawa-poerwadarminta-1939-75-bagian-08-e"),
    ("09", "g", "789-bausastra-jawa-poerwadarminta-1939-75-bagian-09-g"),
    ("10", "h", "790-bausastra-jawa-poerwadarminta-1939-75-bagian-10-h"),
    ("11", "i", "791-bausastra-jawa-poerwadarminta-1939-75-bagian-11-i"),
    ("12", "y", "792-bausastra-jawa-poerwadarminta-1939-75-bagian-12-y"),
    ("13", "k", "793-bausastra-jawa-poerwadarminta-1939-75-bagian-13-k"),
    ("14", "l", "794-bausastra-jawa-poerwadarminta-1939-75-bagian-14-l"),
    ("15", "m", "795-bausastra-jawa-poerwadarminta-1939-75-bagian-15-m"),
    ("16", "n", "796-bausastra-jawa-poerwadarminta-1939-75-bagian-16-n"),
    ("17", "ny", "797-bausastra-jawa-poerwadarminta-1939-75-bagian-17-ny"),
    ("18", "ng", "798-bausastra-jawa-poerwadarminta-1939-75-bagian-18-ng"),
    ("19", "u", "799-bausastra-jawa-poerwadarminta-1939-75-bagian-19-u"),
    ("20", "o", "800-bausastra-jawa-poerwadarminta-1939-75-bagian-20-o"),
    ("21", "p", "801-bausastra-jawa-poerwadarminta-1939-75-bagian-21-p"),
    ("22", "r", "802-bausastra-jawa-poerwadarminta-1939-75-bagian-22-r"),
    ("23", "s", "803-bausastra-jawa-poerwadarminta-1939-75-bagian-23-s"),
    ("24", "t", "804-bausastra-jawa-poerwadarminta-1939-75-bagian-24-t"),
    ("25", "c", "805-bausastra-jawa-poerwadarminta-1939-75-bagian-25-c"),
    ("26", "th", "806-bausastra-jawa-poerwadarminta-1939-75-bagian-26-th"),
    ("27", "w", "807-bausastra-jawa-poerwadarminta-1939-75-bagian-27-w"),
    ("28", "z", "808-bausastra-jawa-poerwadarminta-1939-75-bagian-28-z"),
]

BASE = "https://www.sastra.org/bahasa-dan-budaya/kamus-dan-leksikon/"
ARCHIVE = "https://web.archive.org/web/2024id_/"


def section_url(slug: str) -> str:
    return BASE + slug


def _decompress(data: bytes, encoding: str | None) -> bytes:
    if encoding and "gzip" in encoding.lower():
        try:
            return gzip.decompress(data)
        except OSError:
            return data
    return data


def fetch(url: str, timeout: int = 90) -> bytes:
    """Fetch one page with curl, falling back to urllib."""
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; spellcheck-jawa/0.1; +https://sastra.org)",
        "Accept-Encoding": "gzip",
    }
    try:
        result = subprocess.run(
            [
                "curl",
                "-sL",
                "--compressed",
                "--max-time",
                str(timeout),
                "-A",
                headers["User-Agent"],
                url,
            ],
            capture_output=True,
            check=False,
        )
        if result.returncode == 0 and len(result.stdout) > 10_000:
            return result.stdout
    except (OSError, subprocess.SubprocessError):
        pass

    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read()
        return _decompress(data, response.headers.get("Content-Encoding"))


def fetch_all(use_archive: bool = True, delay: float = 2.0) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for number, _initial, slug in SECTIONS:
        target = RAW_DIR / f"{number}.html"
        if target.exists() and target.stat().st_size > 10_000:
            print(f"cached  {target.name}")
            continue
        url = section_url(slug)
        print(f"fetch   {target.name}  {url}")
        data: bytes | None = None
        try:
            data = fetch(url)
        except (OSError, urllib.error.URLError) as exc:
            print(f"  direct fetch failed: {exc}", file=sys.stderr)
        if (data is None or len(data) < 10_000) and use_archive:
            print("  trying web.archive.org")
            try:
                data = fetch(ARCHIVE + url)
            except (OSError, urllib.error.URLError) as exc:
                print(f"  archive fetch failed: {exc}", file=sys.stderr)
        if not data or len(data) < 10_000:
            raise SystemExit(f"could not fetch {url}")
        target.write_bytes(data)
        time.sleep(delay)


def _strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", " ", value)


def normalise(text: str) -> str:
    """Fold the 1939 diacritics and punctuation to the modern input alphabet."""
    text = text.lower()
    text = text.replace("ê", "e").replace("è", "e").replace("é", "e")
    text = text.replace("’", "").replace("'", "")
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalise_accents(text: str) -> str:
    """Fold punctuation but keep the taling/pepet distinction.

    In the Bausastra, ``ê`` is pepet, ``è``/``é`` are taling, and a plain
    ``e`` is also taling.  The output uses ``ê`` and ``é`` only.
    """
    text = text.lower()
    text = text.replace("ě", "ê").replace("ĕ", "ê")
    text = text.replace("è", "é")
    # In the Bausastra a plain e is taling, not pepet.
    text = text.replace("e", "é")
    text = text.replace("’", "").replace("'", "")
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def expand_headword(headword: str) -> list[str]:
    """Return the unaccented single-token forms represented by a headword."""
    return _expand_headword(headword, normalise, _clean_forms)


def expand_accented_headword(headword: str) -> list[str]:
    """Return the single-token forms, preserving ê (pepet) and é (taling)."""
    return _expand_headword(headword, normalise_accents, _clean_accented_forms)


def _expand_headword(
    headword: str,
    normalise_func: Callable[[str], str],
    clean_func: Callable[[str], list[str]],
) -> list[str]:
    """Return the single-token forms represented by one <dt> headword.

    The Bausastra uses:
      * commas/semicolons for variants: ``abadi, abadiyah``
      * parentheses for optional material: ``mêcèl(-i)``, ``(m)bok``
      * parentheses around a whole variant group: ``(abyag, abyak)``
      * hyphens for compounds and reduplication: ``abdi-dalêm``
    """
    headword = normalise_func(headword)
    if not headword or "..." in headword or re.search(r"\d", headword):
        return []

    # Split top-level commas/semicolons.
    parts: list[str] = []
    depth = 0
    current = ""
    for char in headword:
        if char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        if char in ",;" and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    parts.append(current)

    forms: list[str] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue

        # A whole headword in parentheses is a variant group.
        if part.startswith("(") and part.endswith(")"):
            inner = part[1:-1]
            for variant in re.split(r"[,;]", inner):
                forms.extend(clean_func(variant))
            continue

        # Base form without any parenthetical material.
        base = re.sub(r"\([^)]*\)", "", part)
        forms.extend(clean_func(base))

        # Forms with one optional group inserted.
        for group in re.findall(r"\(([^)]*)\)", part):
            if not group or any(c in group for c in " ,;."):
                continue
            replacement = group[1:] if group.startswith("-") else group
            with_group = part.replace(f"({group})", replacement, 1)
            forms.extend(clean_func(with_group))

            # Optional material after a vowel can replace that vowel:
            # sangga(-u)wang -> sangguwang
            if group.startswith("-") and group[1:]:
                index = part.find(f"({group})")
                if index > 0 and part[index - 1] in "aeiou":
                    forms.extend(
                        clean_func(
                            part[: index - 1] + group[1:] + part[index + len(group) + 2 :]
                        )
                    )

        # Form with every optional group inserted, but no hyphen left behind.
        all_groups = re.sub(r"\((-?)([^)]*)\)", lambda m: m.group(2), part)
        forms.extend(clean_func(all_groups))

    return forms


def _clean_forms(value: str) -> list[str]:
    return _clean_form_value(normalise(value), accented=False)


def _clean_accented_forms(value: str) -> list[str]:
    return _clean_form_value(normalise_accents(value), accented=True)


def _clean_form_value(value: str, *, accented: bool) -> list[str]:
    value = re.sub(r"-+", "-", value).strip("-")
    if not value or " " in value:
        return []
    pattern = r"[a-zéê-]+" if accented else r"[a-z-]+"
    if not re.fullmatch(pattern, value):
        return []
    if value.startswith("-") or value.endswith("-"):
        return []
    if len(value) > 40:
        return []
    return [value]


def parse_pages(raw_dir: Path = RAW_DIR) -> list[tuple[str, str, str]]:
    """Return (lemma, raw headword, section number) rows."""
    rows: list[tuple[str, str, str]] = []
    for number, _initial, _slug in SECTIONS:
        path = raw_dir / f"{number}.html"
        if not path.exists():
            raise SystemExit(f"missing cached page: {path}")
        source = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r"<dt[^>]*>(.*?)</dt>", source, re.S | re.I):
            raw = html.unescape(_strip_tags(match.group(1)))
            raw = re.sub(r"\s+", " ", raw).strip()
            # The colon is the headword marker in the sastra.org HTML.
            headword = raw.split(":", 1)[0].strip()
            if not headword:
                continue
            for lemma in expand_headword(headword):
                rows.append((lemma, headword, number))
                # The Bausastra writes reduplications and compounds with a
                # hyphen.  Hunspell needs the hyphenated form itself, but the
                # parts are also useful headwords (abah-abah -> abah).
                if "-" in lemma:
                    for part in lemma.split("-"):
                        if len(part) >= 2 and re.fullmatch(r"[a-z]+", part):
                            rows.append((part, f"part of {headword}", number))
    return rows


def parse_accented_pages(
    raw_dir: Path = RAW_DIR,
) -> list[tuple[str, str, str, str]]:
    """Return (lemma, accented, raw headword, section number) rows.

    Unlike :func:`parse_pages`, this keeps the Bausastra's ê/è/é marks so
    that the taling/pepet reading can be recovered.
    """
    rows: list[tuple[str, str, str, str]] = []
    for number, _initial, _slug in SECTIONS:
        path = raw_dir / f"{number}.html"
        if not path.exists():
            raise SystemExit(f"missing cached page: {path}")
        source = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r"<dt[^>]*>(.*?)</dt>", source, re.S | re.I):
            raw = html.unescape(_strip_tags(match.group(1)))
            raw = re.sub(r"\s+", " ", raw).strip()
            headword = raw.split(":", 1)[0].strip()
            if not headword or "oe" in headword.lower():
                # "oe" is a Dutch-era spelling (e.g. soe), not a Javanese
                # taling/pepet sequence; leave those few forms unmarked.
                continue
            for accented in expand_accented_headword(headword):
                lemma = accented.replace("ê", "e").replace("é", "e")
                rows.append((lemma, accented, headword, number))
                if "-" in accented:
                    for part in accented.split("-"):
                        if len(part) >= 2 and re.fullmatch(r"[a-zéê]+", part):
                            rows.append(
                                (
                                    part.replace("ê", "e").replace("é", "e"),
                                    part,
                                    f"part of {headword}",
                                    number,
                                )
                            )
    return rows


def write_tsv(rows: list[tuple[str, str, str]], path: Path = OUT_TSV) -> None:
    # Merge duplicate lemmas, keeping every distinct raw spelling in a note.
    merged: dict[str, dict[str, set[str]]] = {}
    for lemma, raw, number in rows:
        entry = merged.setdefault(lemma, {"raw": set(), "sections": set()})
        entry["raw"].add(raw)
        entry["sections"].add(number)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("lemma\traw\tsections\tnote\n")
        for lemma in sorted(merged):
            entry = merged[lemma]
            raw = " | ".join(sorted(entry["raw"]))
            sections = ",".join(sorted(entry["sections"]))
            handle.write(f"{lemma}\t{raw}\t{sections}\tbausastra\n")
    print(f"wrote {path}: {len(merged)} lemmas")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parse", action="store_true", help="parse cached HTML only")
    parser.add_argument("--no-archive", action="store_true", help="do not fall back to web.archive.org")
    args = parser.parse_args()

    if not args.parse:
        fetch_all(use_archive=not args.no_archive)
    rows = parse_pages()
    write_tsv(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
