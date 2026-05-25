import subprocess
import time
import re
import os
import json
import urllib.request
import urllib.error
from datetime import datetime


class OpenCodeClient:
    def __init__(self, model=None, agent=None, timeout=300):
        self.model = model
        self.agent = agent
        self.timeout = timeout

    def run_coding_task(self, prompt, directory):
        cmd = ["opencode", "run", prompt, "--print-logs", "--log-level", "INFO"]
        if self.model:
            cmd.extend(["--model", self.model])
        if self.agent:
            cmd.extend(["--agent", self.agent])

        start_time = datetime.utcnow()
        wall_start = time.monotonic()

        try:
            result = subprocess.run(
                cmd,
                cwd=directory,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env={**os.environ, "OPENCODE_HOME": os.path.expanduser("~/.opencode")},
            )
            wall_end = time.monotonic()
            end_time = datetime.utcnow()
            duration_ms = (wall_end - wall_start) * 1000

            combined_output = result.stdout
            if result.stderr:
                combined_output += "\n--- STDERR ---\n" + result.stderr

            # Detect actual model/provider errors in opencode output
            error_patterns = [
                "ProviderModelNotFoundError",
                "ModelNotFoundError",
                "Provider not found",
                "API key not found",
                "Authentication failed",
                "401 Unauthorized",
                "Connection refused",
                "ConnectionError",
            ]
            model_failed = any(p in combined_output for p in error_patterns)

            telemetry = self._parse_telemetry(combined_output, duration_ms, prompt)
            session_id = self._extract_session_id(combined_output)

            if model_failed:
                content = ""
                is_ok = False
                err_msg = "OpenCode model/provider error"
            else:
                content = combined_output
                is_ok = result.returncode == 0 or bool(result.stdout.strip())
                err_msg = None if is_ok else (result.stderr[:500] if result.stderr else "Non-zero exit")

            conv = {
                "output": combined_output,
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "duration_ms": duration_ms,
                "return_code": result.returncode,
                "session_id": session_id,
                **telemetry,
                "status": "completed" if is_ok else "error",
                "error": err_msg,
                # normalized fields for runner compatibility
                "content": content,
                "latency_ms": duration_ms,
                "ttft_ms": None,
                "output_tok_s": telemetry.get("decode_speed_tps"),
                "prompt_tok_s": telemetry.get("prefill_speed_tps"),
                "inter_token_delay_ms": None,
                "prompt_tokens": telemetry.get("total_input_tokens"),
                "completion_tokens": telemetry.get("total_output_tokens"),
                "total_tokens": (telemetry.get("total_input_tokens") or 0) + (telemetry.get("total_output_tokens") or 0),
            }
            return conv

        except subprocess.TimeoutExpired:
            wall_end = time.monotonic()
            duration_ms = (wall_end - wall_start) * 1000
            return {
                "content": "",
                "latency_ms": duration_ms,
                "ttft_ms": None,
                "output_tok_s": None,
                "prompt_tok_s": None,
                "inter_token_delay_ms": None,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "error": f"Timeout after {self.timeout}s",
                "output": "",
                "start_time": start_time.isoformat(),
                "end_time": datetime.utcnow().isoformat(),
                "duration_ms": duration_ms,
                "return_code": -1,
                "session_id": None,
                "status": "timeout",
                "reasoning_tokens": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "prefill_speed_tps": None,
                "decode_speed_tps": None,
            }
        except FileNotFoundError:
            return {
                "content": "",
                "latency_ms": 0,
                "ttft_ms": None,
                "output_tok_s": None,
                "prompt_tok_s": None,
                "inter_token_delay_ms": None,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "error": "opencode CLI not found in PATH",
                "output": "",
                "start_time": datetime.utcnow().isoformat(),
                "end_time": datetime.utcnow().isoformat(),
                "duration_ms": 0,
                "return_code": -1,
                "session_id": None,
                "status": "error",
                "reasoning_tokens": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "prefill_speed_tps": None,
                "decode_speed_tps": None,
            }

    def _estimate_tokens(self, text):
        return max(1, len(text.split()))

    def _parse_telemetry(self, output, duration_ms, prompt=None):
        total_input = 0
        total_output = 0
        reasoning_tokens = 0
        prefill_speed = None
        decode_speed = None

        input_patterns = [
            r"(?i)(\d+)\s*(?:input|prompt)\s*(?:token)?",
            r"(?i)(?:input|prompt)\s*(?:token)?s?\s*:?\s*(\d+)",
        ]
        for p in input_patterns:
            m = re.search(p, output)
            if m:
                total_input = int(m.group(1))
                break

        output_patterns = [
            r"(?i)(\d+)\s*(?:output|completion|generated)\s*(?:token)?",
            r"(?i)(?:output|completion|generated)\s*(?:token)?s?\s*:?\s*(\d+)",
        ]
        for p in output_patterns:
            m = re.search(p, output)
            if m:
                total_output = int(m.group(1))
                break

        if total_input == 0 and prompt:
            total_input = self._estimate_tokens(prompt)

        stdout_part = output.split("--- STDERR ---")[0] if "--- STDERR ---" in output else output
        if total_output == 0 and stdout_part.strip():
            total_output = self._estimate_tokens(stdout_part)

        reasoning_patterns = [
            r"(?i)(\d+)\s*reasoning\s*(?:token)?",
            r"(?i)(?:reasoning|think)\s*(?:token)?s?\s*:?\s*(\d+)",
        ]
        for p in reasoning_patterns:
            m = re.search(p, output)
            if m:
                reasoning_tokens = int(m.group(1))
                break

        if reasoning_tokens == 0:
            think_blocks = re.findall(r"<think>(.*?)</think>", output, re.DOTALL)
            reasoning_tokens = sum(len(b.split()) for b in think_blocks)

        speed_line = re.search(
            r"(?i)(\d+\.?\d*)\s*tok/s.*?(\d+\.?\d*)\s*tok/s", output
        )
        if speed_line:
            try:
                s1, s2 = float(speed_line.group(1)), float(speed_line.group(2))
                text_between = output[speed_line.end(1) : speed_line.start(2)]
                if re.search(r"(?:prefill|prompt)", text_between, re.IGNORECASE):
                    prefill_speed, decode_speed = s1, s2
                else:
                    prefill_speed, decode_speed = s2, s1
            except ValueError:
                pass

        if prefill_speed is None:
            pm = re.search(r"(?i)(\d+\.?\d*)\s*tok/s.*?(?:prefill|prompt)", output)
            if pm:
                try:
                    prefill_speed = float(pm.group(1))
                except ValueError:
                    pass

        if decode_speed is None:
            dm = re.search(
                r"(?i)(\d+\.?\d*)\s*tok/s.*?(?:decode|generation|completion)", output
            )
            if dm:
                try:
                    decode_speed = float(dm.group(1))
                except ValueError:
                    pass

        if prefill_speed is None and total_input > 0 and duration_ms > 0:
            prefill_speed = round(total_input / (duration_ms / 1000), 2)

        if decode_speed is None and total_output > 0 and duration_ms > 0:
            decode_speed = round(total_output / (duration_ms / 1000), 2)

        return {
            "reasoning_tokens": reasoning_tokens,
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "prefill_speed_tps": round(prefill_speed, 2) if prefill_speed else None,
            "decode_speed_tps": round(decode_speed, 2) if decode_speed else None,
        }

    def _extract_session_id(self, output):
        patterns = [
            r"session\.id=([a-zA-Z0-9_-]+)",
            r"session[_\s]*(?:id|[#:])\s*([a-zA-Z0-9_-]+)",
            r"(?:session|export)\s+([a-zA-Z0-9_-]{8,})",
        ]
        for p in patterns:
            match = re.search(p, output, re.IGNORECASE)
            if match:
                return match.group(1)
        return None

    def get_session_stats(self, session_id=None):
        try:
            cmd = ["opencode", "stats", "--json"]
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=15
            )
            if result.returncode == 0:
                try:
                    return json.loads(result.stdout)
                except json.JSONDecodeError:
                    pass
        except Exception:
            pass
        return {}

    def export_session(self, session_id):
        try:
            cmd = ["opencode", "export", session_id]
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=15
            )
            if result.returncode == 0:
                try:
                    return json.loads(result.stdout)
                except json.JSONDecodeError:
                    return {"raw": result.stdout}
        except Exception:
            pass
        return None


class DirectLLMClient:
    """Direct HTTP client for OpenAI-compatible LLM endpoints.
    
    Bypasses opencode CLI (which requires Responses API in v1.15+).
    Works with any vLLM / OpenAI / compatible endpoint serving /v1/chat/completions.
    """

    def __init__(self, base_url="http://localhost:8000/v1", model=None, api_key="dummy", timeout=300, agent=None):
        self.base_url = base_url.rstrip("/")
        self.model = model or "default"
        self.api_key = api_key
        self.timeout = timeout
        self.agent = agent

    def run_coding_task(self, prompt, directory=None):
        """Send a coding task prompt to the LLM and return structured results."""
        start_time = datetime.utcnow()
        wall_start = time.monotonic()

        messages = [
            {"role": "system", "content": "You are a senior software engineer. Write production-quality code."},
            {"role": "user", "content": prompt},
        ]

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 4096,
            "temperature": 0.3,
            "stream": False,
        }

        try:
            response_data = self._call_api(payload)
        except Exception as e:
            wall_end = time.monotonic()
            duration_ms = (wall_end - wall_start) * 1000
            return {
                "output": "",
                "start_time": start_time.isoformat(),
                "end_time": datetime.utcnow().isoformat(),
                "duration_ms": duration_ms,
                "return_code": -1,
                "session_id": None,
                "error": str(e),
                "status": "error",
                "reasoning_tokens": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "prefill_speed_tps": None,
                "decode_speed_tps": None,
            }

        wall_end = time.monotonic()
        end_time = datetime.utcnow()
        duration_ms = (wall_end - wall_start) * 1000

        # Extract content from response
        content = ""
        reasoning = ""
        if "choices" in response_data and len(response_data["choices"]) > 0:
            msg = response_data["choices"][0].get("message", {})
            content = msg.get("content", "") or ""
            reasoning = msg.get("reasoning", "") or ""

        full_output = content
        if reasoning:
            full_output = f"<think>{reasoning}</think>\n\n{content}"

        # Token usage
        usage = response_data.get("usage", {})
        total_input = usage.get("prompt_tokens", 0)
        total_output = usage.get("completion_tokens", 0)
        reasoning_tokens = usage.get("completion_tokens_details", {}).get("reasoning_tokens", 0) if isinstance(usage.get("completion_tokens_details"), dict) else 0

        # Speed metrics
        prefill_speed = None
        decode_speed = None
        if duration_ms > 0:
            if total_input > 0:
                prefill_speed = round(total_input / (duration_ms / 1000), 2)
            if total_output > 0:
                decode_speed = round(total_output / (duration_ms / 1000), 2)

        return {
            "output": full_output,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "duration_ms": duration_ms,
            "return_code": 0,
            "session_id": None,
            "reasoning_tokens": reasoning_tokens,
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "prefill_speed_tps": prefill_speed,
            "decode_speed_tps": decode_speed,
            "status": "completed",
            "error": None,
        }

    def _call_api(self, payload):
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {e.code}: {body}")
        except urllib.error.URLError as e:
            raise RuntimeError(f"Connection failed: {e.reason}")

    def get_session_stats(self, session_id=None):
        return {}

    def export_session(self, session_id):
        return None
