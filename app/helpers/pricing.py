from decimal import ROUND_HALF_UP, Decimal

from app.core.config import settings

_PER_MILLION = Decimal(1_000_000)
_CENT_PRECISION = Decimal("0.000001")

MODEL_PRICING: dict[str, tuple[Decimal, Decimal]] = {
    "qwen3.5:9b": (Decimal("0.0002"), Decimal("0.0003")),  # local ollama, free
    "llama3.2:latest": (Decimal("0.00019"), Decimal("0.0008")),
    "qwen/qwen3.7-flash": (Decimal("0.10"), Decimal("0.40")),  # OpenRouter approx
}

# Context window sizes (tokens) — mentor UI meter denominator
MODEL_CONTEXT_LIMITS: dict[str, int] = {
    "qwen3.5:9b": 32_768,
    "qwen2.5:3b": 32_768,
    "qwen2.5:7b": 32_768,
    "llama3.2:latest": 128_000,
    "llama-3.3-70b-versatile": 128_000,
    "qwen/qwen3.7-flash": 1_000_000,
    "qwen/qwen2.5-7b-instruct": 128_000,
    "qwen/qwen2.5-72b-instruct": 128_000,
}
DEFAULT_CONTEXT_LIMIT = 32_768

# Substring fallbacks when OPENAI_MODEL slug is not an exact dict key.
_MODEL_CONTEXT_PATTERNS: tuple[tuple[str, int], ...] = (
    ("qwen3.7", 1_000_000),
    ("qwen3.5", 32_768),
    ("qwen2.5", 32_768),
    ("llama-3.3", 128_000),
    ("llama3.2", 128_000),
)


def estimate_cost(
    model: str,
    prompt_tokens: int | None,
    completion_tokens: int | None,
) -> Decimal | None:
    pricing = MODEL_PRICING.get(model)
    if pricing is None:
        return None
    if prompt_tokens is None or completion_tokens is None:
        return None

    input_rate, output_rate = pricing
    total = (
        Decimal(prompt_tokens) * input_rate + Decimal(completion_tokens) * output_rate
    ) / _PER_MILLION
    return total.quantize(_CENT_PRECISION, rounding=ROUND_HALF_UP)


def get_context_limit(model: str) -> int:
    if settings.openai_context_limit is not None:
        return settings.openai_context_limit

    if model in MODEL_CONTEXT_LIMITS:
        return MODEL_CONTEXT_LIMITS[model]

    lowered = model.lower()
    for needle, limit in _MODEL_CONTEXT_PATTERNS:
        if needle in lowered:
            return limit

    return DEFAULT_CONTEXT_LIMIT


def context_remaining(
    context_tokens: int | None, context_limit: int | None
) -> int | None:
    if context_tokens is None or context_limit is None:
        return None
    return max(0, context_limit - context_tokens)
