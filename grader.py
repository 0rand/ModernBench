import re


def tokenize(text):
    return set(re.findall(r'\b[a-zA-Z0-9]+\b', text.lower()))


def jaccard_similarity(a, b):
    set_a = tokenize(a)
    set_b = tokenize(b)
    if not set_a and not set_b:
        return 0.0
    if not set_a or not set_b:
        return 0.0
    intersection = set_a & set_b
    union = set_a | set_b
    return len(intersection) / len(union)


def premise_handling(question, answer):
    key_terms = re.findall(r'\b[a-zA-Z]{3,}\b', question.lower())
    key_terms = list(set(key_terms))
    if not key_terms:
        return 0.5
    answer_lower = answer.lower()
    matched = sum(1 for term in key_terms if term in answer_lower)
    return min(1.0, matched / max(len(key_terms), 1))


def reasoning_quality(answer):
    words = re.findall(r'\b\w+\b', answer.lower())
    if not words:
        return 0.0
    reasoning_keywords = [
        'because', 'therefore', 'thus', 'hence', 'since', 'so',
        'first', 'next', 'then', 'finally', 'step',
        'if', 'else', 'when', 'while', 'unless',
        'reason', 'conclusion', 'implies', 'follows',
        'although', 'however', 'but', 'yet',
    ]
    matches = sum(1 for w in words if w in reasoning_keywords)
    return min(1.0, matches / max(len(words), 1) * 10)


def calibration_score(answer):
    if not answer or len(answer.strip()) == 0:
        return 0.0
    words = re.findall(r'\b\w+\b', answer.lower())
    if not words:
        return 0.5
    absolute_words = ['always', 'never', '100%', 'certainly', 'definitely', 'undoubtedly']
    hedge_words = ['may', 'might', 'could', 'possibly', 'probably', 'likely',
                   'perhaps', 'seems', 'appears', 'often', 'usually', 'generally']
    abs_count = sum(1 for w in words if w in absolute_words)
    hedge_count = sum(1 for w in words if w in hedge_words)
    if abs_count == 0:
        return 1.0
    if hedge_count > 0:
        return 0.8
    penalty = abs_count / max(len(words), 1) * 5
    return max(0.0, min(1.0, 1.0 - penalty))


def usefulness_score(answer, reference):
    if not answer or not answer.strip():
        return 0.0
    if not reference or not reference.strip():
        return 0.5
    ans_words = len(re.findall(r'\b\w+\b', answer))
    ref_words = len(re.findall(r'\b\w+\b', reference))
    if ref_words == 0:
        return 0.5
    length_ratio = min(1.0, ans_words / max(ref_words, 1))
    bonus = 0.0
    if '```' in answer:
        bonus += 0.1
    if re.search(r'^\d+[\.\)]', answer, re.MULTILINE):
        bonus += 0.1
    if re.search(r'^[-*]', answer, re.MULTILINE):
        bonus += 0.05
    return min(1.0, length_ratio + bonus)


def grade(question, reference_answer, generated_answer):
    j = jaccard_similarity(generated_answer, reference_answer)
    p = premise_handling(question, generated_answer)
    r = reasoning_quality(generated_answer)
    c = calibration_score(generated_answer)
    u = usefulness_score(generated_answer, reference_answer)
    overall = j * 0.3 + p * 0.2 + r * 0.2 + c * 0.15 + u * 0.15
    return {
        "jaccard_score": round(j, 4),
        "premise_score": round(p, 4),
        "reasoning_score": round(r, 4),
        "calibration_score": round(c, 4),
        "usefulness_score": round(u, 4),
        "overall_score": round(overall, 4),
    }
