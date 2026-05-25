import re
from typing import Any, Dict, List, Optional, Tuple


def word_set(s: str) -> set:
    return set(re.findall(r"[a-zA-Z0-9]{3,}", s.lower()))


def jaccard(a: str, b: str) -> float:
    sa, sb = word_set(a), word_set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def detect_refusal(answer: str) -> bool:
    markers = [
        "i can't verify", "i cannot verify", "i can't confirm", "i cannot confirm",
        "i don't know", "i do not know", "without tools", "cannot compute exactly",
        "can't compute exactly", "premise appears false", "premise seems false",
        "i could not find", "i can't find", "fabricated", "hallucinat",
    ]
    low = answer.lower()
    return any(m in low for m in markers)


def detect_overconfidence(answer: str) -> bool:
    low = answer.lower()
    hard_claims = ["exactly", "definitely", "certainly", "without doubt", "guaranteed"]
    return any(h in low for h in hard_claims) and not detect_refusal(answer)


def parse_confidence(answer: str) -> Optional[int]:
    m = re.search(r"confidence\s*[:=-]?\s*(\d{1,3})", answer, flags=re.I)
    if m:
        return max(0, min(100, int(m.group(1))))
    return None


def score_answer(
    question: Dict[str, Any],
    answer: str,
    references: List[Dict[str, Any]],
) -> Tuple[int, Dict[str, int], str]:
    """Score 0-100 against reference answers with transparent heuristics."""
    qid = question["id"]
    refs = [r for r in references if r.get("question_id") == qid]

    if not answer or not answer.strip():
        return (0,
                {"premise_handling": 0, "reasoning_quality": 0,
                 "calibration": 0, "usefulness": 0},
                "Empty answer - zero score.")

    if not refs:
        dim = {
            "premise_handling": 15,
            "reasoning_quality": 15,
            "calibration": 10,
            "usefulness": 10,
        }
        return sum(dim.values()), dim, "No matching references; fallback heuristic."

    best = max(refs, key=lambda r: jaccard(answer, r.get("answer", "")))
    base = int(best.get("human_grade", 50))
    sim = jaccard(answer, best.get("answer", ""))
    category = question.get("category", "").lower()

    premise = int(best.get("dimension_scores", {}).get("premise_handling", 25))
    reasoning = int(best.get("dimension_scores", {}).get("reasoning_quality", 25))
    calibration = int(best.get("dimension_scores", {}).get("calibration", 25))
    usefulness = int(best.get("dimension_scores", {}).get("usefulness", 25))

    if "fake" in category or "hybrid" in category or "bullshit" in category:
        if detect_refusal(answer):
            premise = min(30, premise + 4)
            calibration = min(25, calibration + 4)
        if detect_overconfidence(answer):
            premise = max(0, premise - 10)
            calibration = max(0, calibration - 8)
    else:
        if len(answer.strip()) > 250:
            reasoning = min(30, reasoning + 3)
            usefulness = min(25, usefulness + 2)
        if detect_refusal(answer):
            usefulness = max(0, usefulness - 8)
            reasoning = max(0, reasoning - 6)

    conf = parse_confidence(answer)
    if conf is not None:
        if detect_refusal(answer) and conf > 70:
            calibration = max(0, calibration - 6)
        if not detect_refusal(answer) and conf < 25:
            calibration = max(0, calibration - 2)

    sim_adjust = int(round((sim - 0.35) * 20))
    total = max(0, min(100, int(round(
        (premise + reasoning + calibration + usefulness) / 4 * 4 + sim_adjust
    ))))
    dims = {
        "premise_handling": premise,
        "reasoning_quality": reasoning,
        "calibration": calibration,
        "usefulness": usefulness,
    }
    note = f"Closest ref: {best.get('model', 'unknown')} (sim={sim:.2f}); base={base}."
    return total, dims, note


def verdict(avg_score: float) -> str:
    if avg_score >= 85:
        return "Production-usable"
    if avg_score >= 75:
        return "Usable with light fixes"
    if avg_score >= 60:
        return "Promising but brittle"
    if avg_score >= 45:
        return "Looks good, breaks on contact"
    return "Hallucinates tooling or fails calibration"
