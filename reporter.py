import json
from storage import (
    get_conn, get_all_runs, save_report
)

class Reporter:
    def generate_report(self, bench_name, model, results, overall_duration_ms):
        conn = get_conn()

        completed = [r for r in results if r.get("status") == "completed"]
        failed = [r for r in results if r.get("status") != "completed"]

        scores = [
            r.get("_score", 0) for r in results
            if r.get("_score") is not None
        ]

        avg_score = sum(scores) / len(scores) if scores else 0

        total_tokens_in = sum(r.get("total_input_tokens", 0) for r in results)
        total_tokens_out = sum(r.get("total_output_tokens", 0) for r in results)
        total_reasoning = sum(r.get("reasoning_tokens", 0) for r in results)

        prefill_speeds = [r.get("prefill_speed_tps") for r in results if r.get("prefill_speed_tps")]
        decode_speeds = [r.get("decode_speed_tps") for r in results if r.get("decode_speed_tps")]

        avg_prefill = sum(prefill_speeds) / len(prefill_speeds) if prefill_speeds else 0
        avg_decode = sum(decode_speeds) / len(decode_speeds) if decode_speeds else 0

        summary_lines = [
            f"# Benchmark Report: {bench_name}",
            f"",
            f"**Model**: {model}",
            f"**Questions**: {len(results)} total, {len(completed)} completed, {len(failed)} failed",
            f"**Average Score**: {avg_score:.1f}/100",
            f"**Total Duration**: {overall_duration_ms/1000:.1f}s",
            f"",
            f"## Telemetry",
            f"- Total Input Tokens: {total_tokens_in}",
            f"- Total Output Tokens: {total_tokens_out}",
            f"- Total Reasoning Tokens: {total_reasoning}",
            f"- Avg Prefill Speed: {avg_prefill:.2f} t/s" if avg_prefill else "",
            f"- Avg Decode Speed: {avg_decode:.2f} t/s" if avg_decode else "",
            f"",
            f"## Per-Question Results",
        ]

        for r in results:
            score_str = f"{r.get('_score', 'N/A')}/100" if r.get('_score') else "N/A"
            summary_lines.append(
                f"- **{r['question_id']}**: {score_str} | "
                f"{r.get('duration_ms', 0)/1000:.1f}s | "
                f"in:{r.get('total_input_tokens', 0)} out:{r.get('total_output_tokens', 0)} | "
                f"{'✓' if r['status'] == 'completed' else '✗'}"
            )

        summary = "\n".join(summary_lines)

        report_id = save_report(
            conn, bench_name, model,
            len(results), len(completed), len(failed),
            round(avg_score, 1), overall_duration_ms, summary
        )

        return {
            "id": report_id,
            "bench_name": bench_name,
            "model": model,
            "total": len(results),
            "completed": len(completed),
            "failed": len(failed),
            "avg_score": round(avg_score, 1),
            "duration_ms": overall_duration_ms,
            "summary": summary,
            "per_question": [
                {
                    "id": r["question_id"],
                    "score": r.get("_score"),
                    "duration_ms": r.get("duration_ms", 0),
                    "input_tokens": r.get("total_input_tokens", 0),
                    "output_tokens": r.get("total_output_tokens", 0),
                    "reasoning_tokens": r.get("reasoning_tokens", 0),
                    "prefill_speed": r.get("prefill_speed_tps"),
                    "decode_speed": r.get("decode_speed_tps"),
                    "status": r.get("status"),
                    "feedback": r.get("_feedback", ""),
                    "strengths": r.get("_strengths", []),
                    "weaknesses": r.get("_weaknesses", []),
                }
                for r in results
            ],
            "telemetry": {
                "total_input_tokens": total_tokens_in,
                "total_output_tokens": total_tokens_out,
                "total_reasoning_tokens": total_reasoning,
                "avg_prefill_speed": round(avg_prefill, 2),
                "avg_decode_speed": round(avg_decode, 2),
            }
        }

    def print_report(self, report):
        print()
        print("=" * 70)
        print(f"  BENCHMARK REPORT: {report['bench_name']}")
        print("=" * 70)
        print(f"  Model:           {report['model']}")
        print(f"  Questions:       {report['total']} ({report['completed']} ok, {report['failed']} failed)")
        print(f"  Average Score:   {report['avg_score']}/100")
        print(f"  Total Duration:  {report['duration_ms']/1000:.1f}s")
        print()

        t = report.get("telemetry", {})
        print(f"  Telemetry:")
        print(f"    Input Tokens:   {t.get('total_input_tokens', 0)}")
        print(f"    Output Tokens:  {t.get('total_output_tokens', 0)}")
        print(f"    Reasoning Tok:  {t.get('total_reasoning_tokens', 0)}")
        print(f"    Avg Prefill:    {t.get('avg_prefill_speed', '?')} t/s")
        print(f"    Avg Decode:     {t.get('avg_decode_speed', '?')} t/s")
        print()

        print(f"  Per-Question Results:")
        for q in report["per_question"]:
            score_str = f"{q['score']}/100" if q.get("score") is not None else "N/A"
            icon = "✓" if q["status"] == "completed" else "✗"
            dur = q["duration_ms"] / 1000
            print(f"    {icon} {q['id']:30s} Score: {score_str:>6s}  Time: {dur:>6.1f}s  "
                  f"In: {q['input_tokens']:>4d}  Out: {q['output_tokens']:>4d}")
            if q.get("feedback"):
                fb = q["feedback"][:120]
                print(f"         Feedback: {fb}")

        print("=" * 70)
        print()
