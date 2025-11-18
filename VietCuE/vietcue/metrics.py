"""Metrics used in the paper.

* ``accuracy``          - share of items with CSAT > 2 (§5; a lenient pass rate)
* ``Lexicon`` / ``clc`` - Cultural Lexicon Coverage, Eq. (1) (§6)
* ``agreement``         - judge-vs-human agreement metrics of Table 3 (§4)
* ``bootstrap_ci``      - percentile bootstrap used for the control-set CIs (Table 2)
* ``holm``              - Holm step-down correction used for Table 6 (§7.2)
"""
from __future__ import annotations

import random
import re
import statistics
import unicodedata
from pathlib import Path

import numpy as np

from vietcue import paths
from vietcue.utils import load_json

PASS_THRESHOLD = 2   # accuracy counts CSAT > 2 (score-3 "partially correct" passes)


def accuracy(scores) -> float:
    """Share (0-1) of scores strictly above ``PASS_THRESHOLD``."""
    scores = list(scores)
    return sum(1 for s in scores if s > PASS_THRESHOLD) / len(scores)


# -----------------------------------------------------------------------------
# Cultural Lexicon Coverage
# -----------------------------------------------------------------------------
def normalize_vi(text: str) -> str:
    """Lower-case, Unicode NFC, and old-style tone placement -> new style
    (``hoá`` -> ``hóa``, ``uỷ`` -> ``ủy``), so spelling variants match."""
    text = unicodedata.normalize('NFC', text.lower())
    for old, new in _TONE_FIX.items():
        text = text.replace(old, new)
    return text


_TONE_FIX = {'oá': 'óa', 'oà': 'òa', 'oả': 'ỏa', 'oã': 'õa', 'oạ': 'ọa',
             'oé': 'óe', 'oè': 'òe', 'oẻ': 'ỏe', 'oẽ': 'õe', 'oẹ': 'ọe',
             'uý': 'úy', 'uỳ': 'ùy', 'uỷ': 'ủy', 'uỹ': 'ũy', 'uỵ': 'ụy'}


class Lexicon:
    """Cultural lexicon and its whole-word, case-insensitive matcher.

    Default is the revised v2 lexicon (``data/cultural_lexicon_v2.json``):
    175 Vietnam-specific terms, some with aliases that count as the canonical
    term. The original 166-term v1 file is still readable
    (``Lexicon(paths.LEXICON_V1)``) with its original matcher (lower-case only).
    For v2, text and terms are normalized with ``normalize_vi``; terms are matched longest-first with ``(?<![\\w])`` /
    ``(?![\\w])`` boundaries. ``terms_in`` returns canonical terms.
    """

    def __init__(self, path: Path = paths.LEXICON):
        lexicon = load_json(path)
        self.canonical: dict[str, str] = {}
        if isinstance(lexicon, dict) and 'terms' in lexicon:          # v2 format
            self._norm = normalize_vi
            for e in lexicon['terms']:
                c = normalize_vi(e['term'])
                self.canonical[c] = c
                for a in e.get('aliases', []):
                    self.canonical[normalize_vi(a)] = c
        else:                                                          # v1: {domain: [terms]}
            self._norm = str.lower        # v1 keeps the original matcher, so its published numbers reproduce
            for v in lexicon.values():
                for t in v:
                    self.canonical[t.lower()] = t.lower()
        self.terms = sorted(set(self.canonical.values()), key=len, reverse=True)
        surface = sorted(self.canonical, key=len, reverse=True)
        self.pattern = re.compile(r'(?<![\w])(?:' + '|'.join(map(re.escape, surface)) + r')(?![\w])',
                                  re.IGNORECASE | re.UNICODE)

    def terms_in(self, text) -> set[str]:
        """T(t): set of (canonical) lexicon terms occurring in ``text``."""
        if not isinstance(text, str) or not text.strip():
            return set()
        return {self.canonical[m.group(0)] for m in self.pattern.finditer(self._norm(text))}


def clc(gold_terms: set, output_terms: set) -> float | None:
    """CLC(y_hat, y) = |T(y_hat) ∩ T(y)| / |T(y)|; ``None`` if the gold has no term."""
    if not gold_terms:
        return None
    return len(gold_terms & output_terms) / len(gold_terms)


# -----------------------------------------------------------------------------
# Judge-vs-human agreement (Table 3)
# -----------------------------------------------------------------------------
def krippendorff_interval(x, y) -> float:
    """Krippendorff's interval alpha for two raters without missing values."""
    v = np.concatenate([x, y])
    n = len(v)
    expected = np.sum((v[:, None] - v[None, :]) ** 2) / (n * (n - 1))
    return 1 - np.mean((x - y) ** 2) / expected


def agreement(human, judge) -> dict:
    """Agreement of judge scores with a (possibly averaged) human reference.

    L1, L2, <=1pt and alpha use the human reference as is (the mean of two
    annotators can be x.5). Exact match and quadratic-weighted kappa need
    integers, so the reference is rounded with Python ``round`` (ties to even),
    as in the original table script.
    """
    from sklearn.metrics import cohen_kappa_score
    h = np.asarray(human, dtype=float)
    m = np.asarray(judge, dtype=float)
    h_int = np.array([int(round(x)) for x in h])
    return {
        'n': len(h),
        'mean': float(m.mean()),
        'L1': float(np.mean(np.abs(h - m))),
        'L2': float(np.sqrt(np.mean((h - m) ** 2))),
        'EM': float(100 * np.mean(h_int == m)),
        'within1': float(100 * np.mean(np.abs(h - m) <= 1)),
        'kappa_q': float(cohen_kappa_score(h_int, m.astype(int), weights='quadratic')),
        'alpha': float(krippendorff_interval(h, m)),
    }


# -----------------------------------------------------------------------------
# Resampling / multiple comparisons
# -----------------------------------------------------------------------------
def bootstrap_ci(values, n_resamples: int = 2000, seed: int = 3407) -> tuple[float, float]:
    """95% percentile bootstrap CI of the mean (pure-Python RNG, as in Table 2)."""
    rng = random.Random(seed)
    n = len(values)
    means = sorted(statistics.mean(values[rng.randrange(n)] for _ in range(n))
                   for _ in range(n_resamples))
    return means[int(0.025 * n_resamples)], means[int(0.975 * n_resamples)]


def holm(pvalues: dict, alpha: float = 0.05) -> dict:
    """Holm (1979) step-down procedure. Returns ``{key: rejected?}``."""
    order = sorted(pvalues, key=pvalues.get)
    m = len(order)
    rejected, stop = {}, False
    for i, k in enumerate(order):
        if not stop and pvalues[k] <= alpha / (m - i):
            rejected[k] = True
        else:
            stop = True
            rejected[k] = False
    return rejected
