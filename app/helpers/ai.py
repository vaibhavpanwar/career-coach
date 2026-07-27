from openai import OpenAI
import instructor


def get_intructor_client(base_url="http://localhost:11434/v1", api_key="ollama"):
    client = instructor.from_openai(OpenAI(base_url=base_url, api_key=api_key))
    return client


def get_extract_structured(
    messages, response_model, *, temperature=0, client=None, thinking=None, model=None
):
    if client is None:
        client = get_intructor_client()

    if model is None:
        model = "qwen3.5:9b"
    result = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
        extra_body={"reasoning_effort": thinking},  # thinking OFF
        response_model=response_model,
    )
    return result
