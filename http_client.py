import json
import time
from typing import Any, Dict, List

import requests


SYSTEM_PROMPT = "You are a helpful assistant."


def ask_via_openai(
    base_url: str,
    model: str,
    prompt: str,
    timeout: float = 180.0,
    temperature: float = 0.2,
    max_tokens: int = 700,
) -> dict:
    """
    Ask via standard OpenAI-compatible /v1/chat/completions endpoint.

    Supports streaming and non-streaming fallbacks.
    Captures detailed timing metrics: TTFT, prompt speed, generation speed, inter-token delay.
    """
    url = base_url.rstrip("/") + "/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }

    started = time.perf_counter()
    first_token_at = None
    last_token_at = None
    content_parts: List[str] = []
    usage = None
    token_timestamps: List[float] = []

    with requests.post(url, headers=headers, json=payload, timeout=timeout, stream=True) as resp:
        resp.raise_for_status()
        for raw_line in resp.iter_lines(decode_unicode=True):
            if not raw_line:
                continue
            if not raw_line.startswith("data:"):
                continue
            data = raw_line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue
            if chunk.get("usage"):
                usage = chunk["usage"]
            for choice in chunk.get("choices", []):
                delta = choice.get("delta") or {}
                piece = delta.get("content") or delta.get("reasoning")
                if piece:
                    now = time.perf_counter()
                    if first_token_at is None:
                        first_token_at = now
                    last_token_at = now
                    token_timestamps.append(now)
                    content_parts.append(piece)

    ended = time.perf_counter()
    content = "".join(content_parts)
    
    # Calculate metrics
    ttft_ms = None if first_token_at is None else round((first_token_at - started) * 1000, 2)
    latency_ms = round((ended - started) * 1000, 2)
    
    prompt_tokens = (usage or {}).get("prompt_tokens")
    completion_tokens = (usage or {}).get("completion_tokens")
    total_tokens = (usage or {}).get("total_tokens")
    
    # Prompt processing speed (tok/s)
    prompt_tok_s = None
    if prompt_tokens and first_token_at is not None:
        prompt_time_s = first_token_at - started
        if prompt_time_s > 0:
            prompt_tok_s = round(prompt_tokens / prompt_time_s, 3)
    
    # Response generation speed (tok/s)
    output_tok_s = None
    if completion_tokens and first_token_at is not None and last_token_at is not None:
        generation_time_s = last_token_at - first_token_at
        if generation_time_s > 0:
            output_tok_s = round(completion_tokens / generation_time_s, 3)
    
    # Inter-token delay (ms)
    inter_token_delay_ms = None
    if len(token_timestamps) > 1:
        delays = [token_timestamps[i+1] - token_timestamps[i] for i in range(len(token_timestamps)-1)]
        avg_delay_s = sum(delays) / len(delays)
        inter_token_delay_ms = round(avg_delay_s * 1000, 2)

    return {
        "content": content,
        "latency_ms": latency_ms,
        "ttft_ms": ttft_ms,
        "output_tok_s": output_tok_s,
        "prompt_tok_s": prompt_tok_s,
        "inter_token_delay_ms": inter_token_delay_ms,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "error": None if content else "Empty response",
    }
