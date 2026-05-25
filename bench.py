#!/usr/bin/env python3
"""ModernBench - LLM Benchmark Tool"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

from runner import BenchRunner
from http_client import ask_via_openai
from opencode_client import OpenCodeClient
from scoring import score_answer


def parse_questions(path: str) -> list:
    questions = []
    current = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            m = re.match(r"^##\s+(\S+)", line)
            if m:
                if current:
                    questions.append(current)
                current = {"id": m.group(1)}
            elif line.startswith("id:"):
                current["id"] = line[3:].strip()
            elif line.startswith("category:"):
                current["category"] = line[9:].strip()
            elif line.startswith("mode:"):
                current["mode"] = line[5:].strip()
            elif line.startswith("directory:"):
                current["directory"] = line[10:].strip()
            elif line.startswith("prompt:"):
                current["prompt"] = line[7:].strip()
            else:
                if "prompt" in current and line:
                    current["prompt"] += "\n" + line
    if current:
        questions.append(current)
    return questions


def load_references(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(prog="bench", description="ModernBench - LLM Benchmark Tool")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Run command
    run_p = subparsers.add_parser("run", help="Run a benchmark")
    run_p.add_argument("-M", "--model", required=True, help="Model name (for HTTP client and run_group)")
    run_p.add_argument("--opencode-model", default=None, help="Model name for OpenCode CLI (defaults to --model)")
    run_p.add_argument("-u", "--url", default="http://localhost:8000/v1", help="API endpoint URL")
    run_p.add_argument("--api-key", default="", help="API key (default: none)")
    run_p.add_argument("--questions", default="questions.md", help="Questions file (default: questions.md)")
    run_p.add_argument("--references", default="references.json", help="References file (default: references.json)")
    run_p.add_argument("-m", "--mode", default="openai", choices=["openai", "opencode", "mixed"],
                       help="Run mode: openai=HTTP only, opencode=CLI only, mixed=per-question (default: openai)")
    run_p.add_argument("--max-tokens", type=int, default=4096, help="Max output tokens (default: 4096)")
    run_p.add_argument("--temperature", type=float, default=0.0, help="Temperature (default: 0.0)")
    run_p.add_argument("--timeout", type=int, default=300, help="Per-question timeout seconds (default: 300)")
    run_p.add_argument("--opencode-dir", default="/home/xraan/SourceGym/src", help="Default OpenCode working directory")
    run_p.add_argument("--output-dir", default=None, help="Output directory for results")
    run_p.add_argument("--dashboard", action="store_true", help="Start dashboard server after run")

    # Dashboard command
    dash_p = subparsers.add_parser("dashboard", help="Start web dashboard")
    dash_p.add_argument("--port", type=int, default=8866, help="Port (default: 8866)")
    dash_p.add_argument("--no-browser", action="store_true", help="Don't open browser")

    args = parser.parse_args()

    if args.command == "run":
        questions = parse_questions(args.questions)
        references_raw = load_references(args.references)

        # References: pass raw list (score_answer iterates as list, not dict)

        # HTTP client - handles the endpoint URL including /v1
        if args.mode in ("openai", "mixed"):
            def http_client(prompt="", timeout=300, temperature=0.0, max_tokens=4096, **kwargs):
                return ask_via_openai(
                    base_url=args.url,
                    model=args.model,
                    prompt=prompt,
                    timeout=timeout,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
        else:
            http_client = None

        # OpenCode client
        if args.mode in ("opencode", "mixed"):
            opencode_client = OpenCodeClient(model=args.opencode_model, timeout=args.timeout)
        else:
            opencode_client = None

        run_group = f"{args.model}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

        runner = BenchRunner()
        runner.run_benchmark(
            questions=questions,
            references=references_raw,
            model=args.model,
            run_group=run_group,
            mode=args.mode,
            http_client=http_client,
            opencode_client=opencode_client,
            opencode_dir=args.opencode_dir,
            output_dir=args.output_dir,
            timeout=args.timeout,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            api_key=args.api_key,
        )

        if args.dashboard:
            from dashboard import start_dashboard
            print("\nStarting dashboard...")
            start_dashboard(port=8866, open_browser=False)

    elif args.command == "dashboard":
        from dashboard import start_dashboard
        start_dashboard(port=args.port, open_browser=not args.no_browser)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
