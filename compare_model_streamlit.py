import os
import time

import streamlit as st
from openai import APIError, AuthenticationError, OpenAI, PermissionDeniedError, RateLimitError


DEFAULT_MODEL_A = "gpt-4o"
DEFAULT_MODEL_B = "gpt-4o-mini"
DEFAULT_JUDGE_MODEL = "gpt-4o-mini"


def get_client(api_key: str) -> OpenAI:
    return OpenAI(api_key=api_key)


def call_model(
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
    prompt: str,
    model_a: str,
    response_a: str,
    model_b: str,
    response_b: str,
    max_tokens: int,
) -> tuple[str, float]:
    judge_prompt = f"""
You are an impartial evaluator comparing two AI responses to the same prompt.

Prompt:
{prompt}

Response A from {model_a}:
{response_a}

Response B from {model_b}:
{response_b}

Evaluate using:
1. Correctness and factual reliability
2. Clarity
3. Usefulness
4. Conciseness

Return this exact structure:
Winner: A, B, or Tie
Reason: short explanation
Improve A: one suggestion
Improve B: one suggestion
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


def show_api_error(error: Exception) -> None:
    if isinstance(error, AuthenticationError):
        st.error("API key is invalid or revoked.")
    elif isinstance(error, PermissionDeniedError):
        st.error("This API key does not have permission for one of the selected models.")
        st.code(str(error))
    elif isinstance(error, RateLimitError):
        st.error("Quota or rate limit error. Check Billing, Usage, and Limits in the OpenAI dashboard.")
        st.code(str(error))
    elif isinstance(error, APIError):
        st.error("OpenAI API error.")
        st.code(str(error))
    else:
        st.error("Unexpected error.")
        st.code(str(error))


st.set_page_config(
    page_title="Model Compare UX",
    page_icon="M",
    layout="wide",
)

st.title("Model Compare UX")
st.caption("Compare two OpenAI models, then use a third model as the judge.")

with st.sidebar:
    st.header("Settings")

    env_key = os.getenv("OPENAI_API_KEY", "")
    api_key = st.text_input(
        "OpenAI API key",
        value=env_key,
        type="password",
        help="You can paste a key here or set OPENAI_API_KEY in PowerShell.",
    )

    model_a = st.text_input("Model A", value=DEFAULT_MODEL_A)
    model_b = st.text_input("Model B", value=DEFAULT_MODEL_B)
    judge_model = st.text_input("Judge model", value=DEFAULT_JUDGE_MODEL)

    temperature = st.slider(
        "Temperature for Model A/B",
        min_value=0.0,
        max_value=2.0,
        value=0.7,
        step=0.1,
    )
    max_tokens = st.number_input(
        "Max tokens for Model A/B",
        min_value=1,
        max_value=4096,
        value=256,
        step=32,
    )
    judge_max_tokens = st.number_input(
        "Max tokens for judge",
        min_value=1,
        max_value=4096,
        value=400,
        step=32,
    )

prompt = st.text_area(
    "Prompt",
    value="Explain the difference between temperature and top_p in one sentence.",
    height=140,
)

compare = st.button("Compare models", type="primary", use_container_width=True)

if compare:
    if not api_key:
        st.warning("Please enter OPENAI_API_KEY in the sidebar or set it in your environment.")
        st.stop()
    if not prompt.strip():
        st.warning("Please enter a prompt.")
        st.stop()

    client = get_client(api_key)

    try:
        with st.status("Calling models...", expanded=True) as status:
            st.write(f"Calling {model_a}")
            response_a, latency_a = call_model(
                client=client,
                model=model_a,
                prompt=prompt,
                temperature=temperature,
                max_tokens=int(max_tokens),
            )

            st.write(f"Calling {model_b}")
            response_b, latency_b = call_model(
                client=client,
                model=model_b,
                prompt=prompt,
                temperature=temperature,
                max_tokens=int(max_tokens),
            )

            st.write(f"Judging with {judge_model}")
            judgment, judge_latency = judge_responses(
                client=client,
                judge_model=judge_model,
                prompt=prompt,
                model_a=model_a,
                response_a=response_a,
                model_b=model_b,
                response_b=response_b,
                max_tokens=int(judge_max_tokens),
            )
            status.update(label="Done", state="complete", expanded=False)

        st.subheader("Results")

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(f"### Model A: `{model_a}`")
            st.metric("Latency", f"{latency_a:.2f}s")
            st.write(response_a)

        with col_b:
            st.markdown(f"### Model B: `{model_b}`")
            st.metric("Latency", f"{latency_b:.2f}s")
            st.write(response_b)

        st.markdown(f"### Judge: `{judge_model}`")
        st.metric("Judge latency", f"{judge_latency:.2f}s")
        st.write(judgment)

    except Exception as exc:
        show_api_error(exc)
else:
    st.info("Adjust settings, enter a prompt, then click Compare models.")
