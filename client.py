import json
import time
import requests


class APIResponse:
    def __init__(self):
        self.content = ""
        self.ttft_ms = None
        self.decode_tps = None
        self.prompt_tps = None
        self.inter_token_delays = []
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self.duration_ms = None
        self.error = None


def call_model(url, model, api_key, messages, temperature=0.7, max_tokens=4096, max_retries=3):
    resp = APIResponse()
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }

    last_exception = None
    for attempt in range(1, max_retries + 1):
        try:
            start_time = time.time()
            first_token_time = None
            token_times = []
            content_parts = []

            with requests.post(url, headers=headers, json=payload, stream=True, timeout=120) as r:
                if r.status_code >= 500:
                    raise requests.exceptions.HTTPError(f"Server error {r.status_code}")
                if r.status_code != 200:
                    resp.error = f"HTTP {r.status_code}: {r.text}"
                    return resp

                for line in r.iter_lines():
                    if not line:
                        continue
                    decoded = line.decode("utf-8")
                    if not decoded.startswith("data: "):
                        continue
                    data_str = decoded[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    choices = chunk.get("choices", [])
                    if not choices:
                        continue
                    delta = choices[0].get("delta", {})
                    token = delta.get("content", "")
                    if token:
                        if first_token_time is None:
                            first_token_time = time.time()
                        content_parts.append(token)
                        now = time.time()
                        token_times.append(now)

                    usage = chunk.get("usage")
                    if usage:
                        resp.prompt_tokens = usage.get("prompt_tokens", 0)
                        resp.completion_tokens = usage.get("completion_tokens", 0)
                        resp.total_tokens = usage.get("total_tokens", 0)

            end_time = time.time()
            resp.duration_ms = (end_time - start_time) * 1000
            resp.content = "".join(content_parts)

            if first_token_time is not None:
                resp.ttft_ms = (first_token_time - start_time) * 1000
            else:
                resp.ttft_ms = resp.duration_ms

            num_tokens = len(token_times)
            if num_tokens > 1:
                generation_duration = (token_times[-1] - token_times[0])
                if generation_duration > 0:
                    resp.decode_tps = (num_tokens - 1) / generation_duration
                else:
                    resp.decode_tps = num_tokens
                for i in range(1, num_tokens):
                    delay = (token_times[i] - token_times[i - 1]) * 1000
                    resp.inter_token_delays.append(round(delay, 2))
            elif num_tokens == 1:
                resp.decode_tps = 1.0
            else:
                resp.decode_tps = 0.0

            if resp.prompt_tokens and resp.duration_ms:
                resp.prompt_tps = resp.prompt_tokens / (resp.duration_ms / 1000)
            else:
                resp.prompt_tps = 0.0

            if not resp.completion_tokens and content_parts:
                resp.completion_tokens = len(content_parts)
            if not resp.total_tokens:
                resp.total_tokens = resp.prompt_tokens + resp.completion_tokens

            return resp

        except (requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                requests.exceptions.HTTPError) as e:
            last_exception = e
            if attempt < max_retries:
                backoff = 2 ** (attempt - 1)
                time.sleep(backoff)
            continue

    resp.error = f"Failed after {max_retries} retries: {last_exception}"
    return resp
