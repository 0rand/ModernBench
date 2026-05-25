import csv
import json
import io


def export_csv(results):
    output = io.StringIO()
    fieldnames = [
        "question_id", "question_text", "reference_answer", "category",
        "generated_answer", "jaccard_score", "premise_score", "reasoning_score",
        "calibration_score", "usefulness_score", "overall_score",
        "ttft_ms", "decode_tps", "prompt_tps",
        "prompt_tokens", "completion_tokens", "total_tokens", "duration_ms"
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in results:
        writer.writerow(row)
    return output.getvalue()


def export_jsonl(results):
    lines = []
    for row in results:
        obj = dict(row)
        if "inter_token_delays" in obj and isinstance(obj["inter_token_delays"], str):
            try:
                obj["inter_token_delays"] = json.loads(obj["inter_token_delays"])
            except json.JSONDecodeError:
                obj["inter_token_delays"] = []
        lines.append(json.dumps(obj))
    return "\n".join(lines) + "\n"


def export_markdown(run, results):
    lines = []
    lines.append(f"# Benchmark Report\n")
    lines.append(f"**Model:** {run['model']}  ")
    lines.append(f"**URL:** {run['url']}  ")
    lines.append(f"**Temperature:** {run['temperature']}  ")
    lines.append(f"**Max Tokens:** {run['max_tokens']}  ")
    lines.append(f"**Timestamp:** {run['timestamp']}  ")
    lines.append(f"**Status:** {run['status']}\n")

    if not results:
        lines.append("No results to display.\n")
        return "\n".join(lines)

    scores = [r["overall_score"] for r in results if r["overall_score"] is not None]
    avg_overall = sum(scores) / len(scores) if scores else 0
    avg_ttft = sum(r["ttft_ms"] for r in results if r["ttft_ms"]) / max(len(results), 1)
    avg_decode = sum(r["decode_tps"] for r in results if r["decode_tps"]) / max(len(results), 1)

    lines.append("## Summary\n")
    lines.append(f"| Metric | Value |")
    lines.append(f"|--------|-------|")
    lines.append(f"| Total Questions | {len(results)} |")
    lines.append(f"| Avg Overall Score | {avg_overall:.4f} |")
    lines.append(f"| Avg TTFT (ms) | {avg_ttft:.2f} |")
    lines.append(f"| Avg Decode Speed (tok/s) | {avg_decode:.2f} |")

    avg_j = sum(r["jaccard_score"] for r in results if r["jaccard_score"]) / max(len(results), 1)
    avg_p = sum(r["premise_score"] for r in results if r["premise_score"]) / max(len(results), 1)
    avg_r = sum(r["reasoning_score"] for r in results if r["reasoning_score"]) / max(len(results), 1)
    avg_c = sum(r["calibration_score"] for r in results if r["calibration_score"]) / max(len(results), 1)
    avg_u = sum(r["usefulness_score"] for r in results if r["usefulness_score"]) / max(len(results), 1)

    lines.append(f"| Avg Jaccard | {avg_j:.4f} |")
    lines.append(f"| Avg Premise | {avg_p:.4f} |")
    lines.append(f"| Avg Reasoning | {avg_r:.4f} |")
    lines.append(f"| Avg Calibration | {avg_c:.4f} |")
    lines.append(f"| Avg Usefulness | {avg_u:.4f} |\n")

    lines.append("## Per-Category Breakdown\n")
    categories = {}
    for r in results:
        cat = r.get("category", "uncategorized") or "uncategorized"
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(r)

    for cat, cat_results in sorted(categories.items()):
        lines.append(f"### {cat}\n")
        cat_scores = [r["overall_score"] for r in cat_results if r["overall_score"] is not None]
        cat_avg = sum(cat_scores) / len(cat_scores) if cat_scores else 0
        lines.append(f"**Average Score:** {cat_avg:.4f}  ")
        lines.append(f"**Questions:** {len(cat_results)}\n")

    lines.append("## Detailed Results\n")
    lines.append("| # | Question ID | Category | Jaccard | Premise | Reasoning | Calibration | Usefulness | Overall | TTFT(ms) | Decode(tok/s) |")
    lines.append("|---|------------|----------|---------|---------|-----------|-------------|------------|---------|----------|--------------|")
    for i, r in enumerate(results, 1):
        lines.append(
            f"| {i} | {r['question_id']} | {r.get('category', '-')} | "
            f"{r['jaccard_score']:.4f} | {r['premise_score']:.4f} | "
            f"{r['reasoning_score']:.4f} | {r['calibration_score']:.4f} | "
            f"{r['usefulness_score']:.4f} | {r['overall_score']:.4f} | "
            f"{r['ttft_ms']:.1f} | {r['decode_tps']:.1f} |"
        )
    lines.append("")
    return "\n".join(lines)
