"""LLM-as-a-judge on the 0-5 CSAT scale (§4).

One function, ``judge_answer``, replaces the five verbatim copies of
"prompt + Azure GPT-5 call + parser" that existed in the original scripts
(leaderboard, judge validation, cue rewrite, control set, stability rerun).
Request parameters come from ``configs/models.yaml -> judges.gpt5_aspect``:
``azure/gpt-5``, temperature 1, max_tokens 4000.
"""
from __future__ import annotations

from vietcue import llm
from vietcue.prompts import JUDGE_SYSTEM_PROMPT, LEADERBOARD_STRATEGY, PROMPT_FN, parse_score

JUDGE_KEY = 'gpt5_aspect'


def judge_config(key: str = JUDGE_KEY) -> dict:
    return llm.load_model('judges', key)


def judge_answer(question: str, gold: str, answer: str, *, strategy: str = LEADERBOARD_STRATEGY,
                 any_digit_fallback: bool = True, raw_chars: int = 500,
                 cfg: dict | None = None) -> dict:
    """Score one answer. Returns ``{score, raw_response, error}``.

    ``error`` is ``'PARSE_FAIL'`` when the reply has no parsable score, or the
    API error message after three failed attempts. ``raw_chars`` only limits
    how much of the reply is stored (300 in the original leaderboard run,
    500 elsewhere); it does not affect the score.
    """
    cfg = cfg or judge_config()
    prompt = PROMPT_FN[strategy](question, gold, answer)
    raw, err = llm.with_retries(lambda: llm.chat(cfg, prompt, system=JUDGE_SYSTEM_PROMPT))
    if err is not None:
        return {'score': None, 'raw_response': '', 'error': err}
    score = parse_score(raw, strategy, any_digit_fallback=any_digit_fallback)
    return {'score': score, 'raw_response': raw[:raw_chars],
            'error': None if score is not None else 'PARSE_FAIL'}


def judge_metadata(strategy: str = LEADERBOARD_STRATEGY, **extra) -> dict:
    cfg = judge_config()
    return {'judge': cfg['model_id'], 'strategy': strategy, 'temperature': cfg['temperature'],
            'max_tokens': cfg['max_tokens'], **extra}
