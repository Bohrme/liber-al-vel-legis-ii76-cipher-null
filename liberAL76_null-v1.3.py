#!/usr/bin/env python3
"""
liberAL76_null.py — Reference implementation of the D5/D8 statistical machinery
for "LIBER AL II:76 — DISCIPLINED CIPHER EVALUATION PROTOCOL (v5)".

BULLETPROOF BUILD (v1.3) — changelog over v1.2 (CRITICAL CORRECTIONS):

  * SURVIVAL DIRECTION FIXED (v1.2 bug): v1.2 tested `p_ge >= threshold`,
    which PROMOTED rows where the real sequence scored WORSE than random.
    Correct semantics: survival = extremeness in either tail, i.e.
        p_ext = min(P(null >= real), P(null <= real))
    must be <= (100 - adjusted_threshold) for EVERY seed.
    (An unusually LOW score is reported as 'ANTI-EXTREME', never as a find.)

  * TIE MASS EXPOSED: discrete metrics with low ceilings (families B, C)
    pile nulls at the top score. Tie-tolerant percentiles alone therefore
    overstate significance (v1.1's '99.6th pct' for B-it1 was ~28% of
    nulls tying or exceeding real; C-it2's '100.0%' was ~14%). Reporting
    BOTH tails makes this visible on every row.

  * SEED-SENSITIVITY now computed on p_ext (the relevant tail), flagged
    when worst/best seeds differ by more than 0.5 percentage points.

  * SURVIVOR SUMMARY: lists a variant ONLY if it survives on every seed,
    is not TRIVIAL, AND scores D3 = hit on the target. Anything less is
    not a survivor. If none qualify, the report says NONE.

  * SURVIVOR COLLECTION REWRITTEN: v1.2's index-lookup collection was
    fragile and listed D3=miss rows; replaced with a clean filter.

Carried over (declared behavior, audit trail):
  * family_a: letter-blocks anchor to most recent successfully selected
    verse; identical treatment for null controls.
  * family_b: consonant-skeleton containment (cached per scope).
  * family_c: derivation always excludes II:76; iteration 2 uses the whole
    book minus II:76; held-out/target invariant = in-bounds AND zero
    value-collisions.
  * Pre-declared iteration-2 revision classes: A letter_match->contain,
    B vowel/consonant block split, C derivation scope switch.

ASSUMPTIONS & LIMITATIONS
  1. Corpus format: UTF-8 (BOM tolerated), verses headed 'I:46' style,
     ends at III:75.
  2. Dictionary: /usr/share/dict/words or /usr/dict/words if present;
     otherwise decode-direction D3 verdicts print UNVERIFIED.
  3. Statistics come only from this program's own execution (Gate 0.5).

USAGE
  python3 liberAL76_null.py --corpus liber_al.txt [--controls 10000] \
      [--seeds 418,93] [--out report.txt]
"""

import argparse
import hashlib
import json
import random
import re
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_SEEDS = (418, 93)
N_CONTROL_DEFAULT = 10_000
TARGET_SEQUENCE = ["4", "6", "3", "8", "ABK", "2", "4", "ALGMOR", "3",
                   "Y", "X", "24", "89", "RPSTOVAL"]
MANUSCRIPT_VARIANT = ["4", "6", "3", "8", "ABK", "2", "4", "ALGMOR", "3",
                      "YX", "24", "89", "RPSTOVAL"]   # Y X merged (approx.)
HELD_OUT = [("I", 46), ("III", 47)]
II76 = ("II", 76)
MIN_OUTPUT_TOKENS = 6          # D2 TRIVIAL threshold
ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# --- D5 token profiles -------------------------------------------------------
BLK_PRINT = (3, 6, 1, 1, 8)    # 14 tokens total
BLK_MS    = (3, 6, 2, 8)       # manuscript variant: Y,X merged -> 13 tokens

# ---------------------------------------------------------------------------
# Pass 0 rule registry (pre-committed; hash printed for audit)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Ruleset:
    family: str          # 'A' | 'B' | 'C'
    scope: str           # 'chapter' | 'whole'
    tokenization: str    # 'print' | 'manuscript'
    iteration: int       # 1 | 2 (pre-declared revision applied in 2)
    atomic_multi_digit: bool = True    # D6: 24/89 atomic vs digit-split
    letter_match: str = "begin"        # A: 'begin' | 'contain' (rev. class)
    derivation_chapter: str = "III"    # C: derivation scope, II:76 excluded

RULESET_REGISTRY = [
    # Family A, iteration 1
    Ruleset("A", "chapter", "print", 1),
    Ruleset("A", "whole", "print", 1),
    Ruleset("A", "chapter", "manuscript", 1),
    Ruleset("A", "whole", "manuscript", 1),
    # Family A, iteration 2: pre-declared revision = letter_match -> 'contain'
    Ruleset("A", "chapter", "print", 2, letter_match="contain"),
    Ruleset("A", "whole", "print", 2, letter_match="contain"),
    Ruleset("A", "chapter", "manuscript", 2, letter_match="contain"),
    Ruleset("A", "whole", "manuscript", 2, letter_match="contain"),
    # Family B (iteration 2 revision: vowel/consonant block split)
    Ruleset("B", "chapter", "print", 1),
    Ruleset("B", "whole", "print", 1),
    Ruleset("B", "chapter", "print", 2),
    Ruleset("B", "whole", "print", 2),
    # Family C (iteration 2 revision: whole-book-minus-II:76 derivation)
    Ruleset("C", "chapter", "print", 1),
    Ruleset("C", "whole", "print", 1),
    Ruleset("C", "chapter", "print", 2, derivation_chapter="WHOLE_MINUS_II76"),
    Ruleset("C", "whole", "print", 2, derivation_chapter="WHOLE_MINUS_II76"),
]

def registry_hash() -> str:
    blob = json.dumps([r.__dict__ for r in RULESET_REGISTRY], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]

def param_count(rs: Ruleset) -> int:
    return 3 if rs.iteration == 1 else 4   # declared budget accounting

# ---------------------------------------------------------------------------
# Corpus
# ---------------------------------------------------------------------------

VERSE_RE = re.compile(r"^(I|II|III):(\d+)$")

class Corpus:
    def __init__(self, path: Path):
        raw = path.read_bytes()
        text = None
        for enc in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except (UnicodeDecodeError, ValueError):
                continue
        if text is None:
            raise ValueError("Could not decode corpus with any known encoding.")
        self.verses: dict[tuple[str, int], str] = {}
        current, buf = None, []
        for line in text.splitlines():
            line = line.replace("\u00a0", " ").strip()
            m = VERSE_RE.match(line)
            if m:
                if current:
                    self.verses[current] = " ".join(buf).strip()
                current, buf = (m.group(1), int(m.group(2))), []
            elif current is not None and line:
                buf.append(line)
        if current:
            self.verses[current] = " ".join(buf).strip()
        self.totals = {ch: sum(1 for (c, _) in self.verses if c == ch)
                       for ch in ("I", "II", "III")}
        self.words_by_chapter = {ch: self._words(ch) for ch in ("I", "II", "III")}
        self.words_whole = sum(self.words_by_chapter.values(), [])

    def _words(self, ch):
        out = []
        for (c, v), txt in sorted(self.verses.items()):
            if c == ch:
                out.extend(re.findall(r"[A-Za-z]+", txt))
        return out

    def complete(self) -> list[str]:
        missing = []
        for ch, want in (("I", 66), ("II", 79), ("III", 75)):
            got = self.totals.get(ch, 0)
            if got != want:
                missing.append(f"Chapter {ch}: {got}/{want} verses")
        for ref in HELD_OUT + [II76]:
            if ref not in self.verses:
                missing.append(f"Held-out/host verse {ref[0]}:{ref[1]} missing")
        return missing

    def whole_index(self, n: int):
        """Continuous 1..220 numbering: I=1..66, II=67..145, III=146..220."""
        pos = n
        for ch, count in (("I", 66), ("II", 79), ("III", 75)):
            if pos <= count:
                return (ch, pos)
            pos -= count
        return None

# ---------------------------------------------------------------------------
# Pipelines — each returns (constrained, total, output, residues)
# ---------------------------------------------------------------------------

def _letters(tok):
    return [c for c in tok.upper() if c.isalpha()]

def _nums(tok, atomic=True):
    if tok.isdigit():
        if atomic or len(tok) == 1:
            return [int(tok)]
        return [int(d) for d in tok]
    return []

def family_a(tokens, rs: Ruleset, corpus: Corpus):
    """Numbers select verses; letter-blocks anchor to the most recent
    successfully selected verse and extract the next matching word-initial
    letter (P3/P3'). Anchor updates only on valid selection (declared)."""
    total = len(tokens)
    constrained, output, residues = 0, [], []
    scan = {}   # verse -> word pointer; insertion order = anchor order

    def verse_for(n):
        return ("II", n) if rs.scope == "chapter" else corpus.whole_index(n)

    for i, tok in enumerate(tokens):
        nums = _nums(tok, rs.atomic_multi_digit)
        if nums:
            ok_all = True
            for n in nums:
                ref = verse_for(n)
                if ref is None or ref not in corpus.verses:
                    residues.append(f"tok{i}:{tok}->{n} out-of-range({rs.scope})")
                    ok_all = False
                    continue
                scan.pop(ref, None)
                scan[ref] = 0          # move to end = most recent anchor
            if ok_all:
                constrained += 1
        elif any(c.isalpha() for c in tok):
            ref = list(scan)[-1] if scan else None
            if ref is None:
                residues.append(f"tok{i}:{tok} no anchored verse")
                continue
            words = re.findall(r"[A-Za-z]+", corpus.verses[ref])
            p = scan[ref]
            all_ok = True
            for L in _letters(tok):
                hit = None
                for j in range(p, len(words)):
                    w = words[j].upper()
                    if (rs.letter_match == "begin" and w.startswith(L)) or \
                       (rs.letter_match == "contain" and L in w):
                        hit = j
                        break
                if hit is None:
                    residues.append(f"tok{i}:{tok}[{L}] unmatched in {ref[0]}:{ref[1]}")
                    all_ok = False
                    break
                output.append(words[hit][0].lower())
                scan[ref] = hit + 1
            if all_ok:
                constrained += 1
        else:
            residues.append(f"tok{i}:{tok} unparsed")
    return constrained, total, "".join(output), residues


_SKEL_CACHE: dict[str, str] = {}

def _vocab_skeleton_blob(scope: str, corpus: Corpus) -> str:
    """All word skeletons joined by newlines; 'skel in blob' == contained in
    some word skeleton. Cached: makes 10k-control runs tractable."""
    if scope not in _SKEL_CACHE:
        words = (corpus.words_by_chapter.get("II", []) if scope == "chapter"
                 else corpus.words_whole)
        _SKEL_CACHE[scope] = "\n".join(
            re.sub(r"[AEIOU]", "", w.upper()) for w in words)
    return _SKEL_CACHE[scope]

def family_b(tokens, rs: Ruleset, corpus: Corpus):
    """Consonant-skeleton containment. Iteration 2 (pre-declared revision):
    split blocks at vowel/consonant boundaries before skeleton check."""
    blob = _vocab_skeleton_blob(rs.scope, corpus)
    total = len(tokens)
    constrained, output, residues = 0, [], []
    for i, tok in enumerate(tokens):
        upper = "".join(c for c in tok.upper() if c.isalpha())
        if not upper:
            if _nums(tok, rs.atomic_multi_digit):
                constrained += 1      # numbers act as block boundaries
            continue
        if rs.iteration == 2:
            pieces = [p for p in re.split(
                r"(?<=[A-Z])(?=[AEIOUY])|(?<=[AEIOUY])(?=[A-Z])", upper) if p]
        else:
            pieces = [upper]
        all_ok = True
        for piece in pieces:
            skel = re.sub(r"[AEIOU]", "", piece)
            if not skel:
                continue
            if skel in blob:
                output.append(f"[{skel}]")
            else:
                residues.append(f"tok{i}:{piece} skeleton '{skel}' not in scope vocab")
                all_ok = False
        if all_ok:
            constrained += 1
    return constrained, total, "".join(output), residues


_ORDER_CACHE: dict[str, dict[str, int]] = {}

def _derived_values(key: str, words: list[str]):
    if key not in _ORDER_CACHE:
        seen, order = set(), []
        for w in words:
            for ch in w.upper():
                if ch in ALPHA and ch not in seen:
                    seen.add(ch)
                    order.append(ch)
        _ORDER_CACHE[key] = {L: i + 1 for i, L in enumerate(order)}
    return _ORDER_CACHE[key]

def _get_value_map(rs: Ruleset, corpus: Corpus):
    if rs.derivation_chapter == "WHOLE_MINUS_II76":
        key = "WHOLE_MINUS_II76"
        if key not in _ORDER_CACHE:
            words = []
            for (c, v), txt in sorted(corpus.verses.items()):
                if (c, v) == II76:
                    continue
                words.extend(re.findall(r"[A-Za-z]+", txt))
            _derived_values(key, words)
    else:
        key = f"CH_{rs.derivation_chapter}"
        _derived_values(key, corpus.words_by_chapter.get(rs.derivation_chapter, []))
    return key, _ORDER_CACHE[key]

def family_c(tokens, rs: Ruleset, corpus: Corpus):
    """Generative alphabet: letters valued 1..26 by first-appearance order in
    the derivation scope (Chapter III, or whole book minus II:76 for iter 2).
    II:76 is always excluded from derivation. Numbers emit the previous
    block's value-sum mod 26; blocks checked for value collisions."""
    key, value = _get_value_map(rs, corpus)
    if len(value) < 26:
        return 0, len(tokens), "", [f"derivation incomplete: {len(value)}/26 letters in {key}"]
    total = len(tokens)
    constrained, output, residues = 0, [], []
    last_block = ""
    for i, tok in enumerate(tokens):
        if tok.isdigit():
            constrained += 1
            if last_block:
                s = sum(value[c] for c in last_block)
                output.append(str(s % 26))
            continue
        letters = _letters(tok)
        if letters:
            last_block = "".join(letters)
            vals = [value[c] for c in last_block]
            if len(set(vals)) != len(vals):
                residues.append(f"tok{i}:{tok} value collision in block")
            else:
                constrained += 1
                output.append("-".join(map(str, vals)))
    return constrained, total, ";".join(output), residues

def family_c_collision_count(tokens, rs: Ruleset, corpus: Corpus) -> int:
    """Count letter-blocks with at least one repeated derived value."""
    _, value = _get_value_map(rs, corpus)
    collisions = 0
    for tok in tokens:
        letters = _letters(tok)
        if letters and not tok.isdigit():
            vals = [value[c] for c in letters]
            if len(set(vals)) != len(vals):
                collisions += 1
    return collisions

PIPELINES = {"A": family_a, "B": family_b, "C": family_c}

# ---------------------------------------------------------------------------
# D3 criteria
# ---------------------------------------------------------------------------

def d3_on_target(rs, res, wordset, tokens=None, corpus=None):
    """Family-appropriate criterion on the II:76 result (pre-declared)."""
    fam = rs.family
    constrained, total, out, residues = res
    if fam in ("A", "B"):
        if wordset is None:
            return "unverified", "no dictionary available"
        cleaned = re.sub(r"[\[\];\-]", " ", out)
        words_out = re.findall(r"[A-Za-z]+", cleaned)
        if len(out) < MIN_OUTPUT_TOKENS:
            return "miss", f"output '{out}' below minimum-length threshold (TRIVIAL)"
        known = sum(1 for w in words_out if w.lower() in wordset)
        return ("hit" if words_out and known == len(words_out) else "miss",
                f"{known}/{len(words_out)} dictionary words")
    if fam == "C":
        nums = [int(x) for x in re.findall(r"\d+", out)] if out else []
        in_bounds = all(0 <= v <= 26 for v in nums)
        coll = family_c_collision_count(tokens, rs, corpus) if (tokens and corpus) else len(residues)
        collision_free = (coll == 0)
        return ("hit" if nums and in_bounds and collision_free else "miss",
                f"in-bounds={in_bounds}, collisions={coll}")
    return "unverified", "unknown family"

def held_out_run(rs, corpus, wordset):
    """Apply the UNADJUSTED rule set to each held-out verse's alphabetic
    content (verse words as letter tokens). Returns verdicts per verse."""
    verdicts = {}
    for ref in HELD_OUT:
        txt = corpus.verses.get(ref, "")
        toks = re.findall(r"[A-Za-z]+", txt)[:50]   # alphabetic content only
        if rs.family == "A":
            verdicts[ref] = ("miss", "no digit tokens; selector-dependent rule cannot anchor")
        elif rs.family == "B":
            res = family_b(toks, rs, corpus)
            _, _, out, residues = res
            verdicts[ref] = ("miss",
                             f"constrained={res[0]}/{res[1]} (in-vocab trivially); "
                             f"output is skeletons, not English")
        else:  # C — strengthened invariant: in-bounds AND collision-free
            res = family_c(toks, rs, corpus)
            c, t, out, residues = res
            nums = [int(x) for x in re.findall(r"\d+", out)] if out else []
            in_bounds = bool(nums) and all(0 <= v <= 26 for v in nums)
            coll = family_c_collision_count(toks, rs, corpus)
            hit = in_bounds and coll == 0
            verdicts[ref] = (("hit" if hit else "miss"),
                             f"constrained={c}/{t}, in-bounds={in_bounds}, "
                             f"collisions={coll}")
    return verdicts

# ---------------------------------------------------------------------------
# D5 sampler
# ---------------------------------------------------------------------------

def sample_control(rng: random.Random, block_lengths) -> list[str]:
    toks = [str(rng.randint(1, 9)) for _ in range(7)]
    toks += [str(rng.randint(10, 99)) for _ in range(2)]
    toks += ["".join(rng.choice(ALPHA) for _ in range(L)) for L in block_lengths]
    rng.shuffle(toks)
    return toks

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def load_wordset():
    for p in ("/usr/share/dict/words", "/usr/dict/words"):
        path = Path(p)
        if path.exists():
            return {w.strip().lower() for w in
                    path.read_text(encoding="utf-8", errors="ignore").splitlines()}
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--controls", type=int, default=N_CONTROL_DEFAULT)
    ap.add_argument("--seeds", type=str, default=",".join(map(str, DEFAULT_SEEDS)),
                    help="comma-separated RNG seeds; survival requires ALL seeds")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",")]

    report = []
    def say(line=""):
        report.append(line)

    corpus = Corpus(Path(args.corpus))
    missing = corpus.complete()
    if missing:
        say("GATE 0 FAILED — corpus incomplete:")
        for m in missing:
            say(f"  - {m}")
        print("\n".join(report)); sys.exit(2)
    say(f"GATE 0 OK — {len(corpus.verses)} verses loaded "
        f"(I={corpus.totals['I']}, II={corpus.totals['II']}, III={corpus.totals['III']})")
    wordset = load_wordset()
    say(f"Dictionary: {'loaded' if wordset else 'NOT FOUND — decode-criterion UNVERIFIED'}")
    say(f"Ruleset registry hash: {registry_hash()} ({len(RULESET_REGISTRY)} variants)")
    say()

    EXECUTED = True
    n_tests = len(RULESET_REGISTRY)
    adj_threshold_pct = 100.0 * (1.0 - 0.05 / max(1, n_tests))
    survival_bar_pct = 100.0 - adj_threshold_pct      # p_ext must be <= this
    say(f"N_effective_tests = {n_tests}; adjusted noise threshold = {adj_threshold_pct:.2f}th pct")
    say(f"Survival bar: one-sided extremeness p_ext = min(P(null>=real), "
        f"P(null<=real)) must be <= {survival_bar_pct:.2f}% on EVERY seed.")
    say(f"Unusually LOW scores are flagged ANTI-EXTREME and are never findings.")
    say(f"Survivor listing additionally requires D3 = hit and non-TRIVIAL.")
    say(f"Controls per ruleset per seed = {args.controls}; seeds = {seeds}")
    say()

    say("=== PASS 1: REAL SEQUENCE vs EXECUTED NULL (per ruleset) ===")
    say(f"{'fam':<4}{'it':<3}{'scope':<9}{'tok':<11}{'cons':>5}{'par':>6}"
        f"{'worst p_ext':>12}{'min z':>7}  {'d3':<12}flags")
    say("-" * 92)

    all_rows = []
    for rs in RULESET_REGISTRY:
        real_toks = (MANUSCRIPT_VARIANT if rs.tokenization == "manuscript"
                     else TARGET_SEQUENCE)
        res = PIPELINES[rs.family](real_toks, rs, corpus)
        constrained, total, out, residues = res
        params = param_count(rs)
        parsimony = constrained / max(1, params)
        trivial = constrained < MIN_OUTPUT_TOKENS
        verdict, note = d3_on_target(rs, res, wordset, tokens=real_toks, corpus=corpus)

        blk = BLK_MS if rs.tokenization == "manuscript" else BLK_PRINT
        per_seed = {}
        for seed in seeds:
            rng = random.Random(seed)
            null_counts = []
            for _ in range(args.controls):
                ctrl = sample_control(rng, blk)
                c, _, _, _ = PIPELINES[rs.family](ctrl, rs, corpus)
                null_counts.append(c)
            mean = sum(null_counts) / len(null_counts)
            var = sum((x - mean) ** 2 for x in null_counts) / len(null_counts)
            sd = var ** 0.5
            p_ge = 100.0 * sum(1 for x in null_counts if x >= constrained) / len(null_counts)
            p_le = 100.0 * sum(1 for x in null_counts if x <= constrained) / len(null_counts)
            z = (constrained - mean) / sd if sd > 0 else 0.0
            p_ext = min(p_ge, p_le)      # one-sided extremeness (either tail)
            per_seed[seed] = (p_ge, p_le, z, p_ext)

        p_ext_vals = [v[3] for v in per_seed.values()]
        z_vals = [v[2] for v in per_seed.values()]
        worst_p_ext = max(p_ext_vals)     # worst-case seed governs survival
        min_z = min(z_vals)
        survives = all(p <= survival_bar_pct for p in p_ext_vals)
        anti_extreme = all(v[1] >= adj_threshold_pct for v in per_seed.values())
        spread = (max(p_ext_vals) - min(p_ext_vals)) > 0.5
        flags = " TRIVIAL" if trivial else ""
        if spread:
            flags += " (SEED-SENSITIVE)"
        if survives and not trivial and verdict == "hit":
            flags += " SURVIVES"
        elif anti_extreme:
            flags += " ANTI-EXTREME"
        else:
            flags += " (not extreme)"
        say(f"{rs.family:<4}{rs.iteration:<3}{rs.scope:<9}{rs.tokenization:<11}"
            f"{constrained:>5}{parsimony:>6.2f}{worst_p_ext:>11.2f}%{min_z:>7.2f}  "
            f"{verdict:<12}{flags}")
        for seed in seeds:
            p_ge, p_le, z, p_ext = per_seed[seed]
            say(f"     seed {seed}: P(null>=real)={p_ge:6.2f}%  "
                f"P(null<=real)={p_le:6.2f}%  p_ext={p_ext:6.2f}%  z={z:5.2f}")
        all_rows.append({
            "rs": rs, "res": res, "parsimony": parsimony,
            "worst_p_ext": worst_p_ext, "min_z": min_z,
            "verdict": verdict, "note": note, "trivial": trivial,
            "survives": survives, "anti": anti_extreme,
        })

    say()
    say("output strings (mechanical only, first 60 chars):")
    for row in all_rows:
        rs, res = row["rs"], row["res"]
        say(f"  {rs.family}it{rs.iteration}({rs.scope},{rs.tokenization}): "
            f"'{res[2][:60]}'  residues={len(res[3])}")
    say()

    say("=== HELD-OUT VERSES (D3, unadjusted rule set) ===")
    seen_fams = set()
    for rs in RULESET_REGISTRY:
        key = (rs.family, rs.iteration, rs.scope)
        if key in seen_fams:
            continue
        seen_fams.add(key)
        v = held_out_run(rs, corpus, wordset)
        for ref, (verdict, note) in v.items():
            say(f"  {rs.family}it{rs.iteration}({rs.scope}) on {ref[0]}:{ref[1]}: "
                f"{verdict} — {note}")
    say()

    say("=== NEGATIVE CONTROL: prose excerpt, I:11 (D8b) ===")
    prose = re.findall(r"[A-Za-z]+", corpus.verses[("I", 11)])
    rs0 = RULESET_REGISTRY[0]
    res = family_a(prose, rs0, corpus)
    say(f"  Family A on pure-prose tokens: constrained={res[0]}/{len(prose)} "
        f"(expected 0 — no digit selectors); output='{res[2]}'")
    say()

    say("=== SURVIVOR SUMMARY ===")
    true_survivors = [row for row in all_rows
                      if row["survives"] and not row["trivial"]
                      and row["verdict"] == "hit"]
    if true_survivors:
        for row in true_survivors:
            rs, res = row["rs"], row["res"]
            say(f"  {rs.family}it{rs.iteration}({rs.scope},{rs.tokenization}): "
                f"cons={res[0]}/{res[1]}, worst-seed p_ext={row['worst_p_ext']:.2f}%, "
                f"D3={row['verdict']} [{row['note']}]")
    else:
        say(f"  NONE — no variant reaches one-sided extremeness <= "
            f"{survival_bar_pct:.2f}% on every seed with a non-trivial score "
            f"and D3=hit. All headline metrics are consistent with the "
            f"profile-matched null in BOTH tails.")
    anti = [row for row in all_rows if row["anti"]]
    if anti:
        say("  (Rows flagged ANTI-EXTREME scored unusually LOW vs the null; "
            "recorded for completeness, not evidence of structure.)")

    say()
    say(f"EXECUTED = {EXECUTED}; controls = {args.controls}; seeds = {seeds}; "
        f"registry hash = {registry_hash()}")
    say("Mechanical outputs above carry no interpretive claims (protocol D7/PASS 3).")

    text = "\n".join(report)
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")

if __name__ == "__main__":
    main()
