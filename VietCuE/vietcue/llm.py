"""Single entry point for every LLM call in the project.

``chat(cfg, user, system)`` sends one request according to a model entry of
``configs/models.yaml`` (see ``load_model``). Three transport types exist,
each matching code that produced released outputs:

* ``openai``  - OpenAI SDK chat completions with an optional ``base_url``
                (LLM proxy, NVIDIA NIM, vLLM).
* ``litellm`` - ``litellm.completion`` (LiteLLM runner, Azure GPT-5 judge).
* ``native``  - provider SDKs chosen by model-name prefix (Anthropic messages,
                OpenAI Responses API, Google GenAI); the transport of the
                original frontier-filter harness.

Only parameters present in the entry are sent, so an entry without
``temperature`` uses the provider default, exactly as the original run did.
"""
from __future__ import annotations

import os
import threading
import time
from functools import lru_cache

import yaml

from vietcue import paths

try:  # .env at the repository root holds API keys (see .env.example)
    from dotenv import load_dotenv
    load_dotenv(paths.ROOT / '.env')
except ImportError:
    pass


# -----------------------------------------------------------------------------
# configuration
# -----------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _registry() -> dict:
    return yaml.safe_load(paths.MODELS_YAML.read_text(encoding='utf-8'))


def list_models(section: str) -> list[str]:
    """Model keys of one registry section (e.g. ``leaderboard``)."""
    return list(_registry()[section])


def load_model(section: str, key: str) -> dict:
    """Model entry merged with its provider block.

    Entry fields override provider fields (e.g. a per-model ``api_key_env``).
    """
    reg = _registry()
    if key not in reg[section]:
        raise KeyError(f'{key!r} not in section {section!r}; choose from {list(reg[section])}')
    entry = dict(reg[section][key])
    provider = dict(reg['providers'][entry['provider']])
    return {**provider, **entry, 'key': key}


# -----------------------------------------------------------------------------
# transports
# -----------------------------------------------------------------------------
_local = threading.local()


def _openai_client(base_url: str | None, api_key: str | None):
    from openai import OpenAI
    cache = getattr(_local, 'clients', None)
    if cache is None:
        cache = _local.clients = {}
    k = (base_url, api_key)
    if k not in cache:
        cache[k] = OpenAI(base_url=base_url, api_key=api_key)
    return cache[k]


def _messages(user: str, system: str | None) -> list[dict]:
    msgs = [] if system is None else [{'role': 'system', 'content': system}]
    msgs.append({'role': 'user', 'content': user})
    return msgs


def _call_openai(cfg: dict, user: str, system: str | None) -> str:
    base_url = cfg.get('base_url') or (os.getenv(cfg['base_url_env']) if cfg.get('base_url_env') else None)
    api_key = os.getenv(cfg['api_key_env']) if cfg.get('api_key_env') else None
    kwargs = {'model': cfg['model_id'], 'messages': _messages(user, system)}
    if 'max_tokens' in cfg:
        kwargs['max_tokens'] = cfg['max_tokens']
    if 'temperature' in cfg:
        kwargs['temperature'] = cfg['temperature']
    if cfg.get('extra'):
        kwargs['extra_body'] = cfg['extra']
    resp = _openai_client(base_url, api_key or 'EMPTY').chat.completions.create(**kwargs)
    return (resp.choices[0].message.content or '').strip()


def _call_litellm(cfg: dict, user: str, system: str | None) -> str:
    from litellm import completion
    kwargs = {'model': cfg['model_id'], 'messages': _messages(user, system)}
    for field in ('max_tokens', 'temperature'):
        if field in cfg:
            kwargs[field] = cfg[field]
    if cfg.get('api_key_env'):
        kwargs['api_key'] = os.getenv(cfg['api_key_env'])
    if cfg.get('api_base_env'):
        kwargs['api_base'] = os.getenv(cfg['api_base_env'])
    if cfg.get('api_version_env'):
        kwargs['api_version'] = os.getenv(cfg['api_version_env'])
    kwargs.update(cfg.get('extra') or {})
    resp = completion(**kwargs)
    return (resp.choices[0].message.content or '').strip()


def _call_native(cfg: dict, user: str, system: str | None) -> str:
    """Provider SDK call of the original frontier-filter harness (unchanged)."""
    model, name = cfg['model_id'], cfg['model_id'].lower()
    temperature, max_tokens = cfg['temperature'], cfg['max_tokens']
    if name.startswith('claude-'):
        from anthropic import Anthropic
        kwargs = {'model': model, 'max_tokens': max_tokens, 'temperature': temperature,
                  'messages': [{'role': 'user', 'content': user}]}
        if system is not None:
            kwargs['system'] = system
        return Anthropic(api_key=os.getenv('ANTHROPIC_API_KEY')).messages.create(**kwargs).content[0].text
    if name.startswith(('gpt-', 'o1-', 'o3-', 'o4-')):
        from openai import OpenAI
        kwargs = {'model': model, 'temperature': temperature, 'input': user,
                  'max_output_tokens': max_tokens}
        if system is not None:
            kwargs['instructions'] = system
        return OpenAI(api_key=os.getenv('OPENAI_API_KEY')).responses.create(**kwargs).output_text
    if name.startswith('gemini-'):
        from google import genai
        from google.genai import types
        conf = {'temperature': temperature, 'max_output_tokens': max_tokens}
        if system is not None:
            conf['system_instruction'] = system
        resp = genai.Client(api_key=os.getenv('GEMINI_API_KEY')).models.generate_content(
            model=model, contents=user, config=types.GenerateContentConfig(**conf))
        return resp.text
    raise ValueError(f'native transport: unknown model prefix {model!r}')


_TRANSPORTS = {'openai': _call_openai, 'litellm': _call_litellm, 'native': _call_native}


def chat(cfg: dict, user: str, system: str | None = None) -> str:
    """Send one chat request described by a registry entry; return the text."""
    return _TRANSPORTS[cfg['type']](cfg, user, system)


def with_retries(fn, tries: int = 3, rate_limit_wait: int = 10, other_wait: int = 2):
    """Call ``fn()``; on error wait (longer for rate limits) and retry.

    Returns ``(result, None)`` or ``(None, error_message)`` after the last try.
    This is the retry policy shared by the original judge and runner scripts.
    """
    for attempt in range(tries):
        try:
            return fn(), None
        except Exception as e:  # noqa: BLE001 - API errors vary by provider
            msg = str(e)
            if attempt == tries - 1:
                return None, msg[:300]
            is_rate = '429' in msg or 'rate' in msg.lower()
            time.sleep(rate_limit_wait * (attempt + 1) if is_rate else other_wait)
    return None, 'unreachable'
