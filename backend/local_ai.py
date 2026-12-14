"""Shared access to the loopback Ollama instance."""
import json
from threading import Lock

import httpx

from .config import settings

lock = Lock()


def generate(system, prompt, *, format=None, wait=False, model=None):
    if not lock.acquire(timeout=180 if wait else 0):
        raise TimeoutError('本地模型正在处理其他数据，请稍后重试')
    try:
        payload = {
            'model': model or settings.ollama_model, 'stream': False,
            'system': system, 'prompt': json.dumps(prompt, ensure_ascii=False),
            'options': {'temperature': 0, 'num_predict': 220, 'num_ctx': 4096},
        }
        if format is not None:
            payload['format'] = format
        response = httpx.post(f'{settings.ollama_url}/api/generate', timeout=180,
                              trust_env=False, json=payload)
        response.raise_for_status()
        result = response.json()['response'].strip()
        if not result:
            raise ValueError('empty response')
        return result
    except (httpx.HTTPError, ValueError, KeyError, AttributeError) as exc:
        raise RuntimeError(f'本地模型暂不可用，请检查 Ollama 与 {model or settings.ollama_model}') from exc
    finally:
        lock.release()

