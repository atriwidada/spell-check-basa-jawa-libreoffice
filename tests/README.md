# Tests

- `accept.txt` — words and derived forms that must be accepted.
- `reject.txt` — nonsense strings and invalid affix combinations that must be
  rejected.
- Every lemma in `jv_ID.dic` is also looked up, so the dictionary cannot
  silently drop an entry.
- `corpus_sample.txt` — a short Javanese text used to measure token coverage.
- `hyph_expect.txt` — expected hyphenation for selected lexicon words.
- `accents_expect.txt` — expected taling/pepet readings for selected lemmas.
- `data/accents.tsv` is validated when present: every accented form must fold
  back to its lemma, and every lemma must exist in `jv_ID.dic`.

Run the checks with:

```sh
python3 -m pip install -r requirements-dev.txt
python3 scripts/check_dict.py
```

The corpus coverage threshold defaults to 90% and can be overridden with
`MIN_COVERAGE=0.95`.

Without `spylls`, the structural and hyphenation checks still run, but the
lookup and corpus checks are skipped.
