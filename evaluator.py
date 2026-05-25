import json
import re
import subprocess
import os
import urllib.request
import urllib.error
from storage import save_evaluation, get_conn

EVALUATION_PROMPT_TEMPLATE = """You are an expert code reviewer. Evaluate the following coding task result.

## Task
{prompt}

## Model Output
{output}

## Evaluation Criteria
{evaluation_criteria}

Please evaluate the result on a scale of 0-100 based on:
1. **Correctness** (0-40): Does the solution correctly solve the problem?
2. **Code Quality** (0-30): Is the code well-structured, readable, and idiomatic?
3. **Efficiency** (0-20): Is the solution efficient in time and space?
4. **Tool Use** (0-10): How well did the agent use available tools and follow instructions?

Respond ONLY with a valid JSON object (no markdown code blocks, no extra text):
{{
  "score": <integer 0-100>,
  "feedback": "<detailed feedback>",
  "strengths": ["<strength1>", "<strength2>"],
  "weaknesses": ["<weakness1>", "<weakness2>"]
}}
"""

class AgentEvaluator:
    def __init__(self, model=None, timeout=60, direct_url=None):
        self.model = model
        self.timeout = timeout
        self.direct_url = direct_url

    def _call_llm(self, prompt):
        if self.direct_url:
            return self._call_direct(prompt)
        return self._call_opencode(prompt)

    def _call_direct(self, prompt):
        """Call LLM via direct HTTP API."""
        base_url = self.direct_url.rstrip("/")
        if not base_url.endswith("/v1"):
            base_url += "/v1"
        url = f"{base_url}/chat/completions"
        payload = {
            "model": self.model or "default",
            "messages": [
                {"role": "system", "content": "You are a code reviewer. Respond ONLY with valid JSON."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": 1024,
            "temperature": 0.1,
            "stream": False,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": "Bearer dummy",
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                response_data = json.loads(resp.read().decode("utf-8"))
                if "choices" in response_data and len(response_data["choices"]) > 0:
                    content = response_data["choices"][0].get("message", {}).get("content", "")
                    # Strip reasoning tags from content
                    content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                    return content
                return "Error: Unexpected response format"
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            return f"Error: HTTP {e.code}: {body}"
        except urllib.error.URLError as e:
            return f"Error: Connection failed: {e.reason}"

    def _call_opencode(self, prompt):
        cmd = ["opencode", "run", prompt, "--print-logs", "--log-level", "ERROR"]
        if self.model:
            cmd.extend(["--model", self.model])

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env={**os.environ, "OPENCODE_HOME": os.path.expanduser("~/.opencode")}
            )
            return result.stdout
        except Exception as e:
            return f"Error calling LLM: {e}"

    def _parse_evaluation(self, raw_output, output_text):
        json_match = re.search(r"\{[^{}]*\}", raw_output, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        json_match = re.search(r"```(?:json)?\s*\n?(\{.*?\})\n?```", raw_output, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        return {
            "score": 50,
            "feedback": "Could not parse structured evaluation. Review output manually.",
            "strengths": [],
            "weaknesses": ["Evaluation parsing failed"]
        }

    def evaluate(self, prompt, output, criteria=None):
        if criteria is None:
            criteria = [
                "Correctness: Does the solution correctly solve the problem?",
                "Code Quality: Is the code well-structured and readable?",
                "Efficiency: Is the solution efficient?",
                "Tool Use: How well were CLI tools used?"
            ]

        eval_prompt = EVALUATION_PROMPT_TEMPLATE.format(
            prompt=prompt,
            output=output[:8000],
            evaluation_criteria="\n".join(f"- {c}" for c in criteria)
        )

        raw_response = self._call_llm(eval_prompt)
        parsed = self._parse_evaluation(raw_response, output)

        return {
            "score": max(0, min(100, parsed.get("score", 50))),
            "feedback": parsed.get("feedback", "No feedback provided"),
            "strengths": parsed.get("strengths", []),
            "weaknesses": parsed.get("weaknesses", []),
            "criteria": criteria,
        }

    def evaluate_all(self, conn, results, model=None):
        for r in results:
            if r["status"] != "completed":
                save_evaluation(conn, r["id"], 0,
                                f"Task failed: {r.get('error', 'Unknown error')}",
                                [], ["Task did not complete"], [])
                continue

            print(f"  Evaluating {r['question_id']}...", end=" ", flush=True)

            try:
                eval_result = self.evaluate(
                    r["question"],
                    r.get("output_text", ""),
                )

                save_evaluation(
                    conn, r["id"],
                    eval_result["score"],
                    eval_result["feedback"],
                    json.dumps(eval_result["strengths"]),
                    json.dumps(eval_result["weaknesses"]),
                    eval_result["criteria"],
                )
                print(f"score: {eval_result['score']}/100")
            except Exception as e:
                print(f"error: {e}")
                save_evaluation(conn, r["id"], 0, str(e), "[]", "[]", [])
