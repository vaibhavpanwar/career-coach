from decimal import ROUND_HALF_UP, Decimal

_PER_MILLION = Decimal(1_000_000)
_CENT_PRECISION = Decimal("0.000001")

MODEL_PRICING: dict[str, tuple[Decimal, Decimal]] = {
    "qwen3.5:9b": (Decimal("0.0002"), Decimal("0.0003")),  # local ollama, free
    "llama3.2:latest": (Decimal("0.00019"), Decimal("0.0008")),
}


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
