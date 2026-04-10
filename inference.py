"""
Inference Script — SQL Debug OpenEnv
=====================================
MANDATORY environment variables:
  API_BASE_URL   The API endpoint for the LLM
  MODEL_NAME     The model identifier to use for inference
  HF_TOKEN       Your HuggingFace / API key

STDOUT FORMAT (must be exact):
  [START] task=<task_name> env=<benchmark> model=<model_name>
  [STEP]  step=<n> action=<action_str> reward=<0.00> done=<true|false> error=<msg|null>
  [END]   success=<true|false> steps=<n> score=<score> rewards=<r1,r2,...,rn>
"""

import asyncio
import os
import sys
import textwrap
from typing import Optional

from openai import OpenAI

from env.env import SQLDebugEnv
from env.models import SQLAction
from env.tasks import TASKS

# ── Config from environment ────────────────────────────────────────────────────
API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
MODEL_NAME   = os.getenv("MODEL_NAME",   "Qwen/Qwen2.5-72B-Instruct")
API_KEY      = (
    os.getenv("HF_TOKEN")
    or os.getenv("OPENAI_API_KEY")
    or os.getenv("API_KEY", "")
)

BENCHMARK          = "sql_debug_env"
MAX_STEPS          = 8
TEMPERATURE        = 0.2
MAX_TOKENS         = 300
SUCCESS_THRESHOLD  = 0.7   # grader score >= this → success

client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)

# ── Logging helpers (exact required format) ────────────────────────────────────

def log_start(task_name: str):
    print(f"[START] task={task_name} env={BENCHMARK} model={MODEL_NAME}", flush=True)

def log_step(step: int, action: str, reward: float, done: bool, error: Optional[str]):
    action_safe = action.replace("\n", " ").strip()[:120]
    error_str   = error if error else "null"
    done_str    = "true" if done else "false"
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
    if not API_KEY:
        raise RuntimeError(
            "Missing API key. Set HF_TOKEN, OPENAI_API_KEY, or API_KEY before running inference.py."
        )

    if "huggingface.co" in API_BASE_URL and not os.getenv("HF_TOKEN"):
        print(
            "[DEBUG] Using Hugging Face router without HF_TOKEN. "
            "If this is intentional, ensure API_KEY is valid for that endpoint.",
            file=sys.stderr,
            flush=True,
        )

# ── Agent logic ────────────────────────────────────────────────────────────────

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


def build_user_prompt(obs_dict: dict, step: int, history: list) -> str:
    history_text = ""
    if history:
        history_text = "\n\nPrevious attempts:\n" + "\n".join(
            f"  Attempt {i+1}: {h['query']} → reward={h['reward']:.2f}, feedback={h['feedback']}"
            for i, h in enumerate(history[-3:])  # show last 3 attempts
        )

    hint_text = ""
    if obs_dict.get("hint"):
        hint_text = f"\nHint: {obs_dict['hint']}"

    error_text = ""
    if obs_dict.get("error_message"):
        error_text = f"\nLast error: {obs_dict['error_message']}"

    return textwrap.dedent(f"""
        Task: {obs_dict['task_description']}

        Database Schema:
        {obs_dict['schema_info']}

        Broken/Inefficient Query to fix:
        {obs_dict['broken_query']}
        {error_text}{hint_text}{history_text}

        Step {step} — Write the corrected SQL query:
    """).strip()


def get_model_response(prompt: str) -> str:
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

    return response.choices[0].message.content.strip()


# ── Main episode runner ────────────────────────────────────────────────────────

async def run_episode(task_name: str) -> float:
    env = SQLDebugEnv(task_name=task_name)
    obs = await env.reset()
    obs_dict = obs.model_dump()

    log_start(task_name)

    rewards  = []
    history  = []
    steps_taken = 0
    final_score = 0.0
    success = False

    try:
        for step in range(1, MAX_STEPS + 1):
            prompt  = build_user_prompt(obs_dict, step, history)
            query   = get_model_response(prompt)

            action  = SQLAction(query=query)
            result  = await env.step(action)
            obs, reward, done, info = result

            obs_dict = obs.model_dump()
            error    = obs_dict.get("error_message")

            log_step(step, query, reward, done, error)

            rewards.append(reward)
            history.append({
                "query":    query,
                "reward":   reward,
                "feedback": info.get("feedback", ""),
            })
            steps_taken = step
            final_score = info.get("grader_score", 0.0)

            if done:
                success = final_score >= SUCCESS_THRESHOLD
                break

        # If loop ended without done
        if not rewards:
            final_score = 0.0
            success = False

        total_score = sum(rewards) / max(len(rewards), 1)
        total_score = min(max(total_score, 0.0), 1.0)

    except Exception as e:
        print(f"[DEBUG] Episode error: {e}", file=sys.stderr)
        success     = False
        steps_taken = steps_taken or 0
        total_score = 0.0
        rewards     = rewards or [0.0]
    finally:
        try:
            await env.close()
        except Exception as e:
            print(f"[DEBUG] env.close() error: {e}", file=sys.stderr)

        log_end(success, steps_taken, total_score, rewards)

    return total_score


async def main():
    validate_runtime_config()
    task_names = list(TASKS.keys())  # easy, medium, hard
    scores = []

    for task_name in task_names:
        score = await run_episode(task_name)
        scores.append(score)

    overall = sum(scores) / len(scores)
    print(f"\n[SUMMARY] Tasks={len(scores)} AverageScore={overall:.2f}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
