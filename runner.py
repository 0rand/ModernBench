import os
import json
import re
import time
import csv
from pathlib import Path
from typing import Any, Dict, List, Optional
from storage import get_conn, save_run, init_db
from scoring import score_answer


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


class BenchRunner:
    def __init__(self):
        self.results = []

    def run_benchmark(
        self,
        questions: List[Dict],
        references: List[Dict],
        model: str = "",
        run_group: str = "",
        mode: str = "openai",
        http_client=None,
        opencode_client=None,
        opencode_dir: str = "/tmp/modernbench",
        output_dir: Optional[str] = None,
        timeout: float = 180.0,
        temperature: float = 0.2,
        max_tokens: int = 700,
        api_key: str = "",
        extra_params: dict = None,
    ):
        if output_dir:
            outdir = Path(output_dir)
            outdir.mkdir(parents=True, exist_ok=True)
        else:
            outdir = None

        total = len(questions)
        conn = get_conn()
        init_db()

        print(f"\n{'='*60}")
        print(f"  ModernBench - Running {total} benchmark questions")
        print(f"  Model: {model or 'unknown'}")
        print(f"  Run: {run_group}")
        print(f"  Mode: {mode}")
        print(f"{'='*60}\n")

        overall_start = time.monotonic()
        raw_rows = []
        metric_rows = []
        grade_rows = []
        results = []

        for i, q in enumerate(questions, 1):
            qid = q.get("id", f"q{i}")
            prompt = q.get("prompt", "")
            category = q.get("category", "")
            q_mode = q.get("mode", mode)

            print(f"[{i}/{total}] {qid} ({category}): {prompt[:80]}...")

            try:
                if q_mode == "opencode" and opencode_client:
                    workdir = q.get("directory", opencode_dir)
                    if os.path.exists(workdir):
                        import shutil
                        for item in os.listdir(workdir):
                            item_path = os.path.join(workdir, item)
                            if item.startswith("."):
                                continue
                            if os.path.isfile(item_path):
                                os.unlink(item_path)
                            elif os.path.isdir(item_path):
                                shutil.rmtree(item_path)
                    result = opencode_client.run_coding_task(prompt, workdir)
                elif q_mode in ("openai", "mixed") and http_client:
                    result = http_client(
                        prompt=prompt,
                        timeout=timeout,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        api_key=api_key,
                        extra_body=extra_params,
                    )
                elif q_mode == "opencode" and opencode_client:
                    result = opencode_client.run_coding_task(prompt, opencode_dir)
                else:
                    result = {"content": "", "error": "No client configured"}

                answer = result.get("content", "")
                error = result.get("error")

                score, dims, note = score_answer(q, answer, references)

            except Exception as e:
                answer = ""
                score, dims, note = 0, {
                    "premise_handling": 0, "reasoning_quality": 0,
                    "calibration": 0, "usefulness": 0,
                }, f"Exception: {e}"
                error = str(e)
                result = {"latency_ms": None, "ttft_ms": None, "output_tok_s": None,
                          "prompt_tok_s": None, "inter_token_delay_ms": None,
                          "prompt_tokens": None, "completion_tokens": None,
                          "total_tokens": None}

            raw_rows.append({
                "question_id": qid,
                "category": category,
                "prompt": prompt,
                "answer": answer,
                "error": error,
            })
            metric_rows.append({
                "question_id": qid,
                "category": category,
                "latency_ms": result.get("latency_ms"),
                "ttft_ms": result.get("ttft_ms"),
                "output_tok_s": result.get("output_tok_s"),
                "prompt_tok_s": result.get("prompt_tok_s"),
                "inter_token_delay_ms": result.get("inter_token_delay_ms"),
                "prompt_tokens": result.get("prompt_tokens"),
                "completion_tokens": result.get("completion_tokens"),
                "total_tokens": result.get("total_tokens"),
                "error": error,
            })
            grade_rows.append({
                "question_id": qid,
                "category": category,
                "score_0_100": score,
                "premise_handling": dims["premise_handling"],
                "reasoning_quality": dims["reasoning_quality"],
                "calibration": dims["calibration"],
                "usefulness": dims["usefulness"],
                "grader_note": note,
                "error": error,
            })

            run_data = {
                "question_id": qid,
                "category": category,
                "question": prompt,
                "model": model,
                "run_group": run_group,
                "mode": q_mode,
                "agent": None,
                "directory": None,
                "start_time": None,
                "end_time": None,
                "duration_ms": result.get("latency_ms"),
                "status": "completed" if not error else "error",
                "error": error,
                "output_text": answer,
                "score": score,
                "premise_handling": dims["premise_handling"],
                "reasoning_quality": dims["reasoning_quality"],
                "calibration": dims["calibration"],
                "usefulness": dims["usefulness"],
                "grader_note": note,
                "reasoning_tokens": 0,
                "total_input_tokens": result.get("prompt_tokens"),
                "total_output_tokens": result.get("completion_tokens"),
                "prefill_speed_tps": result.get("prompt_tok_s"),
                "decode_speed_tps": result.get("output_tok_s"),
                "ttft_ms": result.get("ttft_ms"),
                "inter_token_delay_ms": result.get("inter_token_delay_ms"),
                "session_id": None,
            }
            results.append(run_data)

            if q_mode == "opencode" and outdir:
                workdir = q.get("directory", opencode_dir)
                if workdir:
                    import shutil
                    coding_out = outdir / "coding-output"
                    coding_out.mkdir(parents=True, exist_ok=True)
                    for item in os.listdir(workdir):
                        if item.startswith("."):
                            continue
                        src = os.path.join(workdir, item)
                        dst = coding_out / item
                        if os.path.isfile(src):
                            shutil.copy2(src, dst)
                        elif os.path.isdir(src):
                            shutil.copytree(src, dst, dirs_exist_ok=True)
                    print(f"  -> Coding output copied to {coding_out}")

            status_icon = "✓" if not error else "✗"
            ttft = result.get('ttft_ms') or 0
            decode = result.get('output_tok_s') or 0
            print(f"  {status_icon} Score: {score}/100 | "
                  f"Time: {(result.get('latency_ms') or 0)/1000:.1f}s | "
                  f"TTFT: {ttft:.0f}ms | "
                  f"Decode: {decode:.1f} t/s | "
                  f"Note: {note[:60]}")
            print()

        overall_duration = (time.monotonic() - overall_start) * 1000
        self.results = results

        # Write output files
        if outdir:
            write_jsonl(outdir / "answers.jsonl", raw_rows)
            write_csv(outdir / "metrics.csv", metric_rows)
            write_csv(outdir / "grades.csv", grade_rows)
            responses_dir = outdir / "responses"
            responses_dir.mkdir(parents=True, exist_ok=True)
            for rr in raw_rows:
                safe_name = re.sub(r'[^\w\-]', '_', rr["question_id"])
                (responses_dir / f"{safe_name}.txt").write_text(rr.get("answer", ""), encoding="utf-8")

        # Store in SQLite
        for r in results:
            save_run(conn, r)

        # Print summary
        valid_scores = [g["score_0_100"] for g in grade_rows if isinstance(g["score_0_100"], int)]
        avg_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0
        failures = sum(1 for r in raw_rows if r["error"])

        print(f"{'='*60}")
        print(f"  Benchmark complete in {overall_duration/1000:.1f}s")
        print(f"  Average Score: {avg_score:.1f}/100")
        print(f"  Completed: {total - failures}/{total}")
        print(f"  Failures: {failures}")
        print(f"{'='*60}\n")

        return results, overall_duration, grade_rows, metric_rows, raw_rows
