from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import uvicorn

from env.env import SQLDebugEnv
from env.models import SQLAction
from env.tasks import TASKS

app = FastAPI(
    title="SQL Debug OpenEnv",
    description="OpenEnv environment for SQL debugging and optimization tasks",
    version="1.0.0",
)

# Global environment instances per task
_envs: dict = {}


def get_env(task_name: str) -> SQLDebugEnv:
    if task_name not in _envs:
        if task_name not in TASKS:
            raise HTTPException(status_code=400, detail=f"Unknown task: {task_name}")
        _envs[task_name] = SQLDebugEnv(task_name=task_name)
    return _envs[task_name]


# ─────────────────────────────────────────────
# Request / Response schemas
# ─────────────────────────────────────────────

class ResetRequest(BaseModel):
    task_name: Optional[str] = "easy_syntax_fix"


class StepRequest(BaseModel):
    task_name: Optional[str] = "easy_syntax_fix"
    query: str


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@app.get("/")
async def root():
    return {
        "name": "sql-debug-env",
        "version": "1.0.0",
        "tasks": list(TASKS.keys()),
        "status": "running",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/reset")
async def reset(request: ResetRequest = None):
    task_name = "easy_syntax_fix"
    if request and request.task_name:
        task_name = request.task_name

    if task_name not in TASKS:
        raise HTTPException(status_code=400, detail=f"Unknown task: {task_name}")

    # Re-create environment for clean reset
    _envs[task_name] = SQLDebugEnv(task_name=task_name)
    env = _envs[task_name]
    obs = await env.reset()
    return {"observation": obs.model_dump()}


@app.post("/step")
async def step(request: StepRequest):
    env = get_env(request.task_name)
    action = SQLAction(query=request.query)
    obs, reward, done, info = await env.step(action)
    return {
        "observation": obs.model_dump(),
        "reward": reward,
        "done": done,
        "info": info,
    }


@app.get("/state")
async def state(task_name: str = "easy_syntax_fix"):
    env = get_env(task_name)
    s = await env.state()
    return {"state": s.model_dump()}


@app.get("/tasks")
async def list_tasks():
    return {
        "tasks": [
            {
                "name": t["name"],
                "difficulty": t["difficulty"],
                "description": t["description"],
                "max_steps": t["max_steps"],
            }
            for t in TASKS.values()
        ]
    }


if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=7860, reload=False)
