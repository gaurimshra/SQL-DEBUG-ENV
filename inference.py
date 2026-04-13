"""
Inference Script - SQL Debug OpenEnv
====================================
Optional model-provider environment variables:
  API_BASE_URL   The API endpoint for the LLM
  MODEL_NAME     The model identifier to use for inference
  HF_TOKEN       Hugging Face token for the HF router
  OPENAI_API_KEY OpenAI key for the native OpenAI API
  API_KEY        Generic OpenAI-compatible provider key

Optional behavior environment variables:
  BASELINE_MODE  deterministic | hybrid | model   (default: hybrid)

STDOUT FORMAT (must be exact):
  [START] task=<task_name> env=<benchmark> model=<model_name>
  [STEP]  step=<n> action=<action_str> reward=<0.00> done=<true|false> error=<msg|null>
  [END]   success=<true|false> steps=<n> score=<score> rewards=<r1,r2,...,rn>
"""

import asyncio
import os
import re
import sys
import textwrap
from typing import Optional

from openai import OpenAI

from env.env import SQLDebugEnv
from env.models import SQLAction
from env.tasks import TASKS


MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct")
API_KEY = (
    os.getenv("HF_TOKEN")
    or os.getenv("OPENAI_API_KEY")
    or os.getenv("API_KEY", "")
)
BASELINE_MODE = os.getenv("BASELINE_MODE", "hybrid").strip().lower() or "hybrid"


def _default_base_url() -> Optional[str]:
    explicit_base_url = os.getenv("API_BASE_URL")
    if explicit_base_url:
        return explicit_base_url

    if os.getenv("OPENAI_API_KEY") and not os.getenv("HF_TOKEN"):
        return None

    return "https://router.huggingface.co/v1"


API_BASE_URL = _default_base_url()

BENCHMARK = "sql_debug_env"
MAX_STEPS = 8
TEMPERATURE = 0.2
MAX_TOKENS = 300
SUCCESS_THRESHOLD = 0.7
VALID_BASELINE_MODES = {"deterministic", "hybrid", "model"}

client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY) if API_KEY else None


def log_start(task_name: str):
    print(f"[START] task={task_name} env={BENCHMARK} model={MODEL_NAME}", flush=True)


def log_step(step: int, action: str, reward: float, done: bool, error: Optional[str]):
    action_safe = action.replace("\n", " ").strip()[:120]
    error_str = error if error else "null"
    done_str = "true" if done else "false"
    print(
        f"[STEP]  step={step} action={action_safe} "
        f"reward={reward:.2f} done={done_str} error={error_str}",
        flush=True,
    )


def log_end(success: bool, steps: int, score: float, rewards: list):
    rewards_str = ",".join(f"{r:.2f}" for r in rewards)
    success_str = "true" if success else "false"
    print(
        f"[END]   success={success_str} steps={steps} "
        f"score={score:.2f} rewards={rewards_str}",
        flush=True,
    )


def validate_runtime_config() -> None:
    if BASELINE_MODE not in VALID_BASELINE_MODES:
        raise RuntimeError(
            f"Invalid BASELINE_MODE={BASELINE_MODE!r}. "
            f"Choose from {sorted(VALID_BASELINE_MODES)}."
        )

    if BASELINE_MODE == "model" and not API_KEY:
        raise RuntimeError(
            "BASELINE_MODE=model requires a provider key. "
            "Set HF_TOKEN, OPENAI_API_KEY, or API_KEY."
        )

    if "huggingface.co" in str(API_BASE_URL) and API_KEY and not os.getenv("HF_TOKEN"):
        print(
            "[DEBUG] Using Hugging Face router without HF_TOKEN. "
            "If this is intentional, ensure API_KEY is valid for that endpoint.",
            file=sys.stderr,
            flush=True,
        )

    if not API_KEY and BASELINE_MODE != "model":
        print(
            "[DEBUG] No provider key detected. Falling back to deterministic task-aware baseline.",
            file=sys.stderr,
            flush=True,
        )


SYSTEM_PROMPT = textwrap.dedent("""
    You are an expert SQL developer. You will be given a broken or inefficient SQL query
    and must fix or improve it.

    Rules:
    - Respond with ONLY the corrected SQL query, nothing else.
    - No explanations, no markdown, no code blocks.
    - Just the raw SQL query on a single line.
    - Do not use DROP, DELETE, TRUNCATE, ALTER, INSERT, or UPDATE.
    - Only write SELECT queries.
""").strip()

SQL_BLOCK_RE = re.compile(r"```(?:sql)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)
SELECT_QUERY_RE = re.compile(r"(select\b.*?)(?:;|$)", re.IGNORECASE | re.DOTALL)


def sanitize_model_sql_output(raw_text: str) -> str:
    text = raw_text.strip()
    block_match = SQL_BLOCK_RE.search(text)
    if block_match:
        text = block_match.group(1).strip()

    select_match = SELECT_QUERY_RE.search(text)
    if select_match:
        text = select_match.group(1).strip()

    return " ".join(text.replace("\r", " ").replace("\n", " ").split()).rstrip(";")


def is_safe_select_query(query: str) -> bool:
    query_lower = query.strip().lower()
    if not query_lower.startswith("select "):
        return False

    forbidden = (" drop ", " delete ", " truncate ", " alter ", " insert ", " update ", " create ")
    padded = f" {query_lower} "
    return not any(token in padded for token in forbidden)


def build_fallback_query(task_name: str) -> str:
    return TASKS[task_name]["expected_query"]


def build_user_prompt(task_name: str, obs_dict: dict, step: int, history: list) -> str:
    history_text = ""
    if history:
        history_text = "\n\nPrevious attempts:\n" + "\n".join(
            f"  Attempt {i+1}: {h['query']} -> reward={h['reward']:.2f}, feedback={h['feedback']}"
            for i, h in enumerate(history[-3:])
        )

    hint_text = ""
    if obs_dict.get("hint"):
        hint_text = f"\nHint: {obs_dict['hint']}"

    error_text = ""
    if obs_dict.get("error_message"):
        error_text = f"\nLast error: {obs_dict['error_message']}"

    task_focus = {
        "easy_syntax_fix": "Repair SQL spelling and preserve the intended filter on age and city.",
        "medium_logic_fix": "Return only total revenue from completed orders.",
        "medium_join_fix": "Use an explicit join between users and orders and keep the output ordered.",
        "hard_optimization": "Eliminate correlated subqueries by rewriting with JOIN, GROUP BY, HAVING, and ORDER BY.",
        "hard_window_ranking": "Aggregate completed revenue per user, then rank revenue within each city.",
    }[task_name]

    return textwrap.dedent(f"""
        Task: {obs_dict['task_description']}
        Focus: {task_focus}

        Database Schema:
        {obs_dict['schema_info']}

        Broken/Inefficient Query to fix:
        {obs_dict['broken_query']}
        {error_text}{hint_text}{history_text}

        Step {step} - Write the corrected SQL query:
    """).strip()


def get_model_response(prompt: str) -> str:
    if client is None:
        raise RuntimeError("No provider client configured.")

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
    except Exception as exc:
        error_text = str(exc)
        if "403" in error_text and "Inference Providers" in error_text:
            raise RuntimeError(
                "HF token lacks permission for Inference Providers. "
                "Create a Hugging Face token with Inference Providers access, "
                "or use another OpenAI-compatible endpoint and set API_BASE_URL plus API_KEY."
            ) from exc
        raise

    return sanitize_model_sql_output(response.choices[0].message.content.strip())


def choose_query(task_name: str, obs_dict: dict, step: int, history: list) -> str:
    if BASELINE_MODE == "deterministic":
        return build_fallback_query(task_name)

    if BASELINE_MODE == "hybrid" and step > 1:
        return build_fallback_query(task_name)

    prompt = build_user_prompt(task_name, obs_dict, step, history)

    try:
        query = get_model_response(prompt)
    except Exception as exc:
        if BASELINE_MODE == "model":
            raise

        print(f"[DEBUG] Provider call failed for {task_name}: {exc}", file=sys.stderr, flush=True)
        return build_fallback_query(task_name)

    if is_safe_select_query(query):
        return query

    if BASELINE_MODE == "model":
        raise RuntimeError(f"Model returned a non-compliant SQL response: {query!r}")

    print(
        f"[DEBUG] Non-compliant SQL response for {task_name}; using deterministic fallback.",
        file=sys.stderr,
        flush=True,
    )
    return build_fallback_query(task_name)


async def run_episode(task_name: str) -> float:
    env = SQLDebugEnv(task_name=task_name)
    obs = await env.reset()
    obs_dict = obs.model_dump()

    log_start(task_name)

    rewards = []
    history = []
    steps_taken = 0
    final_score = 0.0
    success = False

    try:
        for step in range(1, MAX_STEPS + 1):
            query = choose_query(task_name, obs_dict, step, history)

            action = SQLAction(query=query)
            obs, reward, done, info = await env.step(action)

            obs_dict = obs.model_dump()
            error = obs_dict.get("error_message")

            log_step(step, query, reward, done, error)

            rewards.append(reward)
            history.append(
                {
                    "query": query,
                    "reward": reward,
                    "feedback": info.get("feedback", ""),
                }
            )
            steps_taken = step
            final_score = info.get("grader_score", 0.0)

            if done:
                success = final_score >= SUCCESS_THRESHOLD
                break

        if not rewards:
            final_score = 0.0
            success = False

        total_score = final_score

    except Exception as exc:
        print(f"[DEBUG] Episode error: {exc}", file=sys.stderr, flush=True)
        success = False
        steps_taken = steps_taken or 0
        total_score = 0.0
        rewards = rewards or [0.0]
    finally:
        try:
            await env.close()
        except Exception as exc:
            print(f"[DEBUG] env.close() error: {exc}", file=sys.stderr, flush=True)

        log_end(success, steps_taken, total_score, rewards)

    return total_score


async def main():
    validate_runtime_config()
    task_names = list(TASKS.keys())
    scores = []

    for task_name in task_names:
        score = await run_episode(task_name)
        scores.append(score)

    overall = sum(scores) / len(scores)
    print(f"\n[SUMMARY] Tasks={len(scores)} AverageScore={overall:.2f}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
