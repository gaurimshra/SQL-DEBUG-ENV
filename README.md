---
title: SQL Debug OpenEnv
emoji: "🛠️"
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# SQL Debug OpenEnv

A real-world OpenEnv benchmark where an agent must debug and optimize SQL queries against a deterministic SQLite dataset. The environment is designed for the Meta x Scaler OpenEnv Hackathon and focuses on realistic analytics and debugging workflows rather than toy puzzles.

## Why This Is Useful

SQL debugging is a common production task in analytics, backend engineering, BI, and internal tooling. Agents frequently need to:

- repair broken syntax
- fix incorrect business logic
- resolve join bugs that inflate results
- rewrite slow correlated subqueries
- repair ranking and reporting queries with window functions

This environment evaluates those skills through the standard OpenEnv `reset()`, `step()`, and `state()` API.

## Benchmark Design

The environment uses a deterministic SQLite database with three tables:

- `users(id, name, age, email, city, created_at)`
- `orders(id, user_id, amount, status, product, order_date)`
- `products(id, name, category, price, stock)`

The observation includes:

- task name and task description
- schema information
- the broken query
- the last SQL error, if any
- a preview of the latest query result
- progressive hints after repeated failures
- current step count

The action space is a single field:

```json
{
  "query": "corrected SQL query to submit"
}
```

## Tasks

| Task | Difficulty | Max Steps | Focus |
|---|---|---:|---|
| `easy_syntax_fix` | easy | 5 | Fix misspelled SQL keywords |
| `medium_logic_fix` | medium | 6 | Correct a business-logic bug in revenue calculation |
| `medium_join_fix` | medium | 6 | Repair a missing join condition causing a Cartesian product |
| `hard_optimization` | hard | 8 | Rewrite correlated subqueries using `JOIN + GROUP BY + HAVING` |
| `hard_window_ranking` | hard | 8 | Repair and optimize a window-function ranking query |

## Reward Design

Reward is dense, bounded, and shaped for partial progress:

- grader score contributes most of the reward
- fewer steps earns an efficiency bonus
- improving the best score seen so far gives an extra progress signal
- syntax/runtime failures are penalized
- dangerous SQL commands are heavily penalized

Reward is always clamped to `[-1.0, 1.0]`.

## Grading

Each task has a deterministic grader that combines:

- result-set correctness against the expected query
- SQL-structure checks for task-relevant constructs
- partial credit for meaningful intermediate progress
- penalties when a supposedly optimized query still uses the bad pattern

This makes the benchmark more informative than strict exact-string matching.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | environment summary |
| `GET` | `/health` | health check |
| `POST` | `/reset` | reset one task |
| `POST` | `/step` | submit a SQL query |
| `GET` | `/state` | get current task state |
| `GET` | `/tasks` | list available tasks |

### Example: Reset

```bash
curl -X POST http://localhost:7860/reset \
  -H "Content-Type: application/json" \
  -d '{"task_name":"medium_join_fix"}'
```

### Example: Step

```bash
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{"task_name":"medium_join_fix","query":"SELECT users.name, orders.amount FROM users JOIN orders ON users.id = orders.user_id WHERE users.city = '\''Chicago'\'' AND orders.status = '\''completed'\'' ORDER BY users.name, orders.amount"}'
```

## Local Development

```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 7860
python -m unittest discover -s tests -v
```

## Docker

```bash
docker build -t sql-debug-env .
docker run -p 7860:7860 sql-debug-env
```

## Hugging Face Spaces

This repo is configured as a Docker Space. Push to your Space repo and Hugging Face will rebuild automatically.

Required Space metadata is already included at the top of this README.

After deployment, verify:

```bash
curl https://YOUR_SPACE_URL/health

curl -X POST https://YOUR_SPACE_URL/reset \
  -H "Content-Type: application/json" \
  -d '{"task_name":"easy_syntax_fix"}'
```

## Baseline Inference

`inference.py` is the required root-level script for automated evaluation.

Baseline modes:

- `BASELINE_MODE=hybrid` tries the model first and falls back to a deterministic task-aware query if the provider call fails or returns invalid SQL.
- `BASELINE_MODE=deterministic` skips the provider and uses the built-in task-aware baseline immediately.
- `BASELINE_MODE=model` requires a working provider and fails fast if the model cannot be called.

Provider environment variables:

- `HF_TOKEN` for the Hugging Face router
- `OPENAI_API_KEY` for the native OpenAI API
- `API_KEY` for another OpenAI-compatible provider
- `API_BASE_URL` if you want to override the default provider endpoint
- `MODEL_NAME` to choose the model

Recommended PowerShell setup:

```powershell
# Option A: Hugging Face router
$env:HF_TOKEN="hf_your_new_token_with_inference_providers_scope"
$env:API_BASE_URL="https://router.huggingface.co/v1"
$env:MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"
$env:BASELINE_MODE="hybrid"
python inference.py
```

```powershell
# Option B: OpenAI-compatible provider
$env:OPENAI_API_KEY="your_provider_key"
Remove-Item Env:HF_TOKEN -ErrorAction Ignore
Remove-Item Env:API_BASE_URL -ErrorAction Ignore
$env:MODEL_NAME="gpt-4o-mini"
$env:BASELINE_MODE="hybrid"
python inference.py
```

Run it with:

```bash
python inference.py
```

It emits the required structured lines:

- `[START]`
- `[STEP]`
- `[END]`

Notes:

- If Hugging Face returns `403` mentioning `Inference Providers`, revoke the old token and create a new one with Inference Providers permission before rerunning.
- If you want the safest submission run, use `BASELINE_MODE=deterministic`.
- If you want to demonstrate live provider usage while preserving robustness, use `BASELINE_MODE=hybrid`.

## Project Structure

```text
sql-debug-env/
├── env/
│   ├── __init__.py
│   ├── database.py
│   ├── env.py
│   ├── models.py
│   └── tasks.py
├── tests/
│   └── test_smoke.py
├── app.py
├── Dockerfile
├── inference.py
├── openenv.yaml
├── README.md
└── requirements.txt
```

## Submission Checklist

- Space deploys and responds with `200`
- `POST /reset` works on the deployed Space
- `POST /step` works on the deployed Space
- Docker build succeeds
- `openenv validate` passes locally
- `python -m unittest discover -s tests -v` passes locally
- `python inference.py` runs and prints the required `[START]`, `[STEP]`, and `[END]` lines
- A valid provider path is documented and tested locally, or `BASELINE_MODE=deterministic` is used for the final safety run
- all tasks return deterministic grader scores in `[0, 1]`
- `README.md`, `openenv.yaml`, `app.py`, and `inference.py` are consistent about the 5-task benchmark
