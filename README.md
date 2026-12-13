# LIBER AL VLE LEGIS II:76 — Disciplined Cipher Evaluation: Run Archive

**Verdict: NONE.** No pre-registered cipher hypothesis for Liber AL vel Legis II:76
distinguishes the verse from a profile-matched random sequence. This repository is the
complete audit trail of that negative result.

---

## 1. Thesis

Crowley's Liber AL vel Legis II:76 contains a 28-character sequence mixing digits and
letter-blocks (`4 6 3 8 ABK 2 4 ALGMOR 3 Y X 24 89 RPSTOVAL`) that has attracted a
century of claimed decipherments. Nearly all such claims share a defect: they are
validated only against the sequence itself, with no baseline for how often chance
produces equally "clean" results from a short string.

This run applies the opposite discipline: a pre-registered evaluation protocol (v5)
in which three cipher families — each with two pre-declared iterations — were tested
against a Monte Carlo null of 10,000 profile-matched random controls per ruleset per
seed, with two-tailed extremeness thresholds, Bonferroni multiplicity correction,
held-out validation on I:46 and III:47, and negative prose controls.

Key arithmetical ceiling worth stating before any results: the sequence offers only
~19 usable letters. A substitution-type key over 26 letters needs roughly 25–30
characters to be uniquely determined even in principle (unicity distance). **No claimed
decoding of II:76 can be statistically validated from the sequence alone.** Claims to
the contrary are, arithmetically, unfalsifiable narratives.

## 2. Method summary

- **Target sequence** (print tokenization): `4 6 3 8 ABK 2 4 ALGMOR 3 Y X 24 89 RPSTOVAL`
  (14 tokens; numerals atomic). Manuscript variant approximated by merging `Y X` → `YX`
  (13 tokens). The holograph facsimile was not consulted; the true manuscript lineation
  remains an open fork.
- **Families (pre-registered, 16 variants total):**
  - **A — Book-indexed/positional:** numeric tokens select verses (per-chapter or
    whole-book continuous numbering); letter-blocks anchor to the most recently
    selected verse and extract matching word-initial letters. Iteration 2 revision
    (pre-declared): letter match changes from word-initial to word-containing.
  - **B — Consonant-skeleton containment:** letter-blocks must appear as consonant
    skeletons within the scope vocabulary. Iteration 2 revision: blocks split at
    vowel/consonant boundaries first.
  - **C — Generative valuation:** letters valued 1–26 by order of first appearance in
    Chapter III (iteration 1) or whole book minus II:76 (iteration 2; II:76 always
    excluded from derivation to prevent circularity). Digit tokens emit the previous
    block's value-sum mod 26.
- **Free-parameter budget:** 4 per family (rule-derived alphabet orderings count as
  one parameter; no hand-crafted letter tables anywhere).
- **Null (D5):** 10,000 controls per ruleset per seed, generated with the exact token
  profile of II:76 (7 single digits, 2 multi-digit numbers, letter-blocks of the same
  lengths, positions permuted). Seeds 418 and 93 (fixed for reproducibility; values
  nominal, chosen as a nod to the source tradition — they carry no statistical weight).
- **Statistics:** two-tailed one-sided extremeness p_ext = min(P(null ≥ real),
  P(null ≤ real)), worst seed governs survival; Bonferroni-adjusted bar
  α = 0.05/16 → survival requires p_ext ≤ 0.31% on EVERY seed, plus non-trivial
  output (D2, ≥6 letters) plus D3 = hit.
- **Validation (D3):** family-appropriate held-out criteria on I:46 and III:47 —
  dictionary-English for decode output; in-bounds AND collision-free for valuation
  output. Negative control (D8b): Family A on pure prose (expected and observed: 0/13).

## 3. Headline results (report_v13.txt — canonical)

| Variant class | Result |
|---|---|
| Variants surviving all bars | **0 of 16** |
| Best one-sided extremeness | p_ext ≈ 13.9% (Family C, iteration 2) — bar is 0.31% |
| Family B iteration 1 (the "99.6th percentile" candidate) | P(null ≥ real) ≈ 29% — null controls tie or exceed it frequently |
| Family C iteration 2 (the "100th percentile" candidate) | Ceiling artifact; real tail ≈ 13.9% |
| Held-out validations passed | 0 (A: structurally impossible on prose; B: tautological in-vocab check; C: 6 and 16 value collisions) |

**Interpretation.** H1 (deliberate cipher recoverable by analysis alone, via these
families under this budget) is unsupported. The competing hypotheses — mnemonic device,
deliberately unresolvable (per the verse's own closing line), or non-cryptographic —
remain live. This is a negative result about three pre-registered families, not a proof
that II:76 is meaningless.

## 4. The two dissolved false positives (the report's central lesson)

1. **Family B-it1, "99.6th percentile" (v1.1 report).** The tie-tolerant percentile
   counted null controls that *equaled* the real score; ~29% of random sequences tie
   or exceed 12 constrained tokens. Two-tailed reporting (v1.2+) exposed it. Classic
   discrete-metric tie-mass artifact.
2. **Family C-it2, "100th percentile / hit" (v1.1 report).** The metric's ceiling is 14;
   II:76's letter-blocks happen to contain no repeated letters (~15% of random
   profiles share this). The saturated percentile also survived a held-out "hit" under
   the original trivially-satisfiable invariant (values in 0–26). Strengthening the
   invariant to require collision-freedom converted the held-out verdicts to miss.

Additionally, an **inverted survival-sign bug** in v1.2 briefly flagged two
below-random Family A rows as "SURVIVES" — found, diagnosed, and fixed in v1.3. The
full bug log is preserved deliberately: it demonstrates the exact failure mode
(unaudited statistical reasoning silently promoting noise) that this protocol exists
to prevent.

## 5. File manifest

| File | Role |
|---|---|
| `liber_al.txt` | Corpus: all 220 verses, headers `I:46` style, ends at III:75. See witness note (§6). |
| `liberAL76_null-v1.1.py` | First implementation (single seed, tie-tolerant percentile). Contains the percentile flaw. Retained as record. |
| `liberAL76_null-v1.2.py` | Two seeds + strict tail added, but survival direction inverted (bug). Retained as record. |
| `liberAL76_null-v1.3.py` | **Canonical implementation.** Correct p_ext semantics, ANTI-EXTREME demotion, guarded survivor summary. Any future rule addition requires a re-run under a NEW registered hash. |
| `report_v11.txt` | Run under v1.1: shows both false positives as first seen. |
| `report_v12.txt` | Run under v1.2: strict tails introduced; direction bug visible (`SURVIVES` on below-random rows). |
| `report_v13.txt` | **Canonical report (sealed verdict).** Survivor summary: NONE. |
| `SHA256SUMS` | Integrity manifest. Regenerate and verify with `sha256sum -c SHA256SUMS` after any sanctioned change. |

Known cross-version caveat: never compare metric VALUES across report versions —
held-out collision counts for C-it1 are degenerate (incomplete 26-letter derivation) in
all versions and differ cosmetically between them; every version records miss.

## 6. Corpus witness note (COMPLETE BEFORE SHARING)

`liber_al.txt` was transcribed from: **Aleister Crowley's Four Books of Magick: Book Four, Liber ABA**, retrieved
**10 December, 2026**. Typography normalized to ASCII (straight apostrophes; guillemets
retained). Multi-line verses joined with single spaces preserving word order. The
following merged-verse headers in the source were resolved by allocating bodies per the
standard edition: **II:1–5, II:8–9, III:1–2, III:6–9** — this is the one human
intervention in the corpus; verify against the intended witness before treating results
as edition-specific. Lineation information was NOT preserved (flat file by design);
the manuscript-aware tokenization fork therefore remains approximate throughout.

Crowley, Aleister. Aleister Crowley's Four Books of Magick: Book Four, Liber ABA. Introduction by Stephen Skinner. London: Watkins Publishing, 2021.

Registry hash of the pre-committed rulesets: `600942aaba40c196` (16 variants).

## 7. Reproducing the run

Requires Python 3.8+ (stdlib only). Dictionary file optional at `/usr/share/dict/words`
(absent → decode-criteria print UNVERIFIED; valuation criteria unaffected).

```bash
sha256sum -c SHA256SUMS          # verify integrity
python3 liberAL76_null-v1.3.py --corpus liber_al.txt --controls 1000   # smoke test
python3 liberAL76_null-v1.3.py --corpus liber_al.txt --controls 10000 \
    --seeds 418,93 --out report_check.txt
diff report_check.txt report_v13.txt   # must be byte-identical
```

Seed-invariance check: `--seeds 12345,7` should also yield a NONE verdict
(per-cell percentiles may shift trivially; survival requires ALL seeds).

## 8. Extending this work honestly

Any new cipher hypothesis (fourth family, alternative tokenization from the actual
holograph, geometric keys from III:47) must be added the same way: pre-declare the
rules in the registry, re-hash, re-run the null at full controls, and accept the
result — including NONE. The pipeline exists precisely to make the honest path cheaper
than the dishonest one.

Mechanical outputs in all reports (letter strings, value strings, residues) carry NO
interpretive claims by protocol (D7). Any resonance a reader perceives in them is
post-hoc and is not evidence.

## 9. License

This repository contains two kinds of content, licensed separately:

- **Code** (`liberAL76_null.py`, `liberAL76_null-v1.1.py`, `liberAL76_null-v1.2.py`,
  `liberAL76_null-v1.3.py`): licensed under the **MIT License** — see the `LICENSE`
  file. You are free to use, modify, and redistribute the pipeline, including for your
  own cipher evaluations; attribution appreciated but not required beyond the license
  notice.

- **Documentation and reports** (`README.md`, `report_v11.txt`, `report_v12.txt`,
  `report_v13.txt`): licensed under **Creative Commons Attribution 4.0 International
  (CC BY 4.0)** — https://creativecommons.org/licenses/by/4.0/. You may quote, repost,
  and adapt with attribution.

- **`liber_al.txt`**: *Liber AL vel Legis* (1904) is in the **public domain**; this
  transcription asserts no additional restrictions over the underlying work. The
  transcription as a formatting artifact is offered under CC0
  (https://creativecommons.org/publicdomain/zero/1.0/).

If your jurisdiction or use case requires a single license for the whole repository,
treat everything as CC BY 4.0.
