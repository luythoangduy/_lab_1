import os
import textwrap
import time
from typing import Any

from openai import APIError, AuthenticationError, OpenAI, PermissionDeniedError, RateLimitError


DEFAULT_MODEL_A = "gpt-4o"
DEFAULT_MODEL_B = "gpt-4o-mini"
DEFAULT_JUDGE_MODEL = "gpt-4o-mini"


def ask_text(label: str, default: str) -> str:
    value = input(f"{label} [{default}]: ").strip()
    return value or default


def ask_float(label: str, default: float, min_value: float, max_value: float) -> float:
    while True:
        raw = input(f"{label} [{default}]: ").strip()
        if not raw:
            return default
        try:
            value = float(raw)
        except ValueError:
            print("Please enter a number.")
            continue
        if min_value <= value <= max_value:
            return value
        print(f"Please enter a value from {min_value} to {max_value}.")


def ask_int(label: str, default: int, min_value: int, max_value: int) -> int:
    while True:
        raw = input(f"{label} [{default}]: ").strip()
        if not raw:
            return default
        try:
            value = int(raw)
        except ValueError:
            print("Please enter a whole number.")
            continue
        if min_value <= value <= max_value:
            return value
        print(f"Please enter a value from {min_value} to {max_value}.")


def chat(
    client: OpenAI,
    model: str,
    prompt: str,
    temperature: float,
    max_tokens: int,
) -> tuple[str, float]:
    start = time.perf_counter()
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    latency = time.perf_counter() - start
    return response.choices[0].message.content or "", latency


def judge_responses(
    client: OpenAI,
    judge_model: str,
    user_prompt: str,
    model_a: str,
    response_a: str,
    model_b: str,
    response_b: str,
    max_tokens: int,
) -> tuple[str, float]:
    judge_prompt = f"""
You are an impartial evaluator comparing two AI responses to the same user prompt.

User prompt:
{user_prompt}

Response A from {model_a}:
{response_a}

Response B from {model_b}:
{response_b}

Evaluate the responses using these criteria:
1. Correctness and factual reliability
2. Clarity
3. Usefulness for the user
4. Conciseness

Return:
- Winner: A, B, or Tie
- Short reason
- One improvement suggestion for each response
""".strip()

    start = time.perf_counter()
    response = client.chat.completions.create(
        model=judge_model,
        messages=[{"role": "user", "content": judge_prompt}],
        temperature=0.2,
        max_tokens=max_tokens,
    )
    latency = time.perf_counter() - start
    return response.choices[0].message.content or "", latency


def print_block(title: str, body: Any, width: int = 100) -> None:
    print("\n" + "=" * width)
    print(title)
    print("=" * width)
    text = str(body).strip()
    if not text:
        print("(empty)")
        return
    for paragraph in text.splitlines():
        print(textwrap.fill(paragraph, width=width) if paragraph else "")


def main() -> None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("OPENAI_API_KEY is not set.")
        print('PowerShell example: $env:OPENAI_API_KEY="sk-..."')
        raise SystemExit(1)

    client = OpenAI(api_key=api_key)

    print("\nModel Compare UX")
    print("Type settings, then enter prompts. Type 'quit' or 'exit' to stop.\n")

    model_a = ask_text("Model A", DEFAULT_MODEL_A)
    model_b = ask_text("Model B", DEFAULT_MODEL_B)
    judge_model = ask_text("Judge model", DEFAULT_JUDGE_MODEL)
    temperature = ask_float("Temperature for Model A/B", 0.7, 0.0, 2.0)
    max_tokens = ask_int("Max tokens for Model A/B", 256, 1, 4096)
    judge_max_tokens = ask_int("Max tokens for judge", 400, 1, 4096)

    while True:
        prompt = input("\nPrompt> ").strip()
        if prompt.lower() in {"quit", "exit"}:
            break
        if not prompt:
            continue

        try:
            response_a, latency_a = chat(client, model_a, prompt, temperature, max_tokens)
            response_b, latency_b = chat(client, model_b, prompt, temperature, max_tokens)
            judgment, judge_latency = judge_responses(
                client=client,
                judge_model=judge_model,
                user_prompt=prompt,
                model_a=model_a,
                response_a=response_a,
                model_b=model_b,
                response_b=response_b,
                max_tokens=judge_max_tokens,
            )
        except AuthenticationError:
            print("API key is invalid or revoked.")
            raise SystemExit(1)
        except PermissionDeniedError as exc:
            print("The API key does not have permission for this model/resource.")
            print(exc)
            continue
        except RateLimitError as exc:
            print("Quota or rate limit error.")
            print(exc)
            continue
        except APIError as exc:
            print("OpenAI API error.")
            print(exc)
            continue

        print_block(f"Model A: {model_a} | latency: {latency_a:.2f}s", response_a)
        print_block(f"Model B: {model_b} | latency: {latency_b:.2f}s", response_b)
        print_block(f"Judge: {judge_model} | latency: {judge_latency:.2f}s", judgment)


if __name__ == "__main__":
    main()
