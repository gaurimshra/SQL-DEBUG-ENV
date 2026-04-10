---
title: SQL Debug OpenEnv
emoji: "🛠️"
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# SQL Debug OpenEnv 🛠️

A real-world **OpenEnv** environment where an AI agent must **debug and optimize SQL queries**.

Submitted for the **Meta × Scaler OpenEnv Hackathon**.

---

## 🎯 Environment Description

Real-world developers debug SQL queries every day. This environment simulates that task:
the agent receives a broken or inefficient SQL query and must fix it by submitting corrected
SQL through the standard OpenEnv `step()` / `reset()` / `state()` API.

The environment uses an **in-memory SQLite database** with realistic tables (users, orders, products)
pre-populated with sample data, so all grading is fully deterministic and reproducible.

---

## 📋 Tasks

| Task | Difficulty | Max Steps | Description |
|------|-----------|-----------|-------------|
| `easy_syntax_fix` | Easy | 5 | Fix misspelled SQL keywords (SELCT → SELECT) |
| `medium_logic_fix` | Medium | 6 | Fix logic errors — query runs but returns wrong results |
| `hard_optimization` | Hard | 8 | Rewrite correlated subqueries using JOIN + GROUP BY |

---

## 🔭 Observation Space

```json
{
  "task_name":        "string  — name of the current task",
  "task_description": "string  — what the agent must accomplish",
  "schema_info":      "string  — database table schemas",
  "broken_query":     "string  — the query that needs to be fixed",
  "error_message":    "string|null — SQL error if last attempt failed",
  "query_result":     "string|null — sample output of last submitted query",
  "hint":             "string|null — hint revealed after 2+ failed attempts",
  "step_count":       "integer — current step number"
}
```

---

## ⚡ Action Space

```json
{
  "query": "string — the corrected SQL query to submit"
}
```

---

## 🏆 Reward Function

| Event | Reward |
|-------|--------|
| Grader score × 0.8 | 0.0 – 0.8 |
| Step efficiency bonus | 0.0 – 0.2 |
| Query syntax error | -0.1 |
| Dangerous command (DROP, DELETE…) | -0.5 |

Reward is always clamped to **[-1.0, 1.0]**.

---

## 🚀 Setup & Usage

### Local Development

```bash
# Clone the repo
git clone https://huggingface.co/spaces/YOUR_USERNAME/sql-debug-env
cd sql-debug-env

# Install dependencies
pip install -r requirements.txt

# Run the server
uvicorn app:app --host 0.0.0.0 --port 7860
```

### Docker

```bash
docker build -t sql-debug-env .
docker run -p 7860:7860 sql-debug-env
```

### Deploy to Hugging Face Spaces

1. Create a new Hugging Face Space.
2. Select `Docker` as the SDK.
3. Push this repository to the Space repository.
4. Wait for the container build to finish.
5. Verify the deployed API:

```bash
curl https://YOUR_SPACE_URL/health

curl -X POST https://YOUR_SPACE_URL/reset \
  -H "Content-Type: application/json" \
  -d '{"task_name": "easy_syntax_fix"}'
```

If you plan to run the baseline script with a hosted model endpoint, add these Space secrets in Hugging Face Settings:

- `API_BASE_URL`
- `MODEL_NAME`
- `HF_TOKEN`

### Run Baseline Inference

```bash
export API_BASE_URL="https://router.huggingface.co/v1"
export MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"
export HF_TOKEN="your_hf_token_here"

python inference.py
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/` | Environment info |
| GET  | `/health` | Health check |
| POST | `/reset` | Reset environment |
| POST | `/step` | Submit SQL action |
| GET  | `/state` | Get current state |
| GET  | `/tasks` | List all tasks |

### Example: Reset

```bash
curl -X POST http://localhost:7860/reset \
  -H "Content-Type: application/json" \
  -d '{"task_name": "easy_syntax_fix"}'
```

### Example: Step

```bash
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{"task_name": "easy_syntax_fix", "query": "SELECT name, age, email FROM users WHERE age > 25 AND city = '\''New York'\''"}'
```

---

## 📊 Baseline Scores

| Task | Model | Score |
|------|-------|-------|
| easy_syntax_fix | Qwen2.5-72B | ~0.90 |
| medium_logic_fix | Qwen2.5-72B | ~0.75 |
| hard_optimization | Qwen2.5-72B | ~0.55 |

---

## 📁 Project Structure

```
sql-debug-env/
├── env/
│   ├── __init__.py       # Package exports
│   ├── env.py            # SQLDebugEnv main class
│   ├── tasks.py          # 3 tasks + graders
│   ├── database.py       # SQLite setup and query runner
│   └── models.py         # Pydantic typed models
├── app.py                # FastAPI server
├── inference.py          # Baseline inference script
├── openenv.yaml          # OpenEnv metadata
├── Dockerfile            # Container definition
├── requirements.txt      # Python dependencies
└── README.md             # This file
```

---

## 🏷️ Tags

`openenv` `sql` `code` `debugging` `real-world`
