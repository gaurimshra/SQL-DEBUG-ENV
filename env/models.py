from pydantic import BaseModel
from typing import Optional, Any, Dict


class SQLAction(BaseModel):
    query: str  # The SQL query the agent submits


class SQLObservation(BaseModel):
    task_name: str
    task_description: str
    schema_info: str
    broken_query: str
    error_message: Optional[str] = None
    query_result: Optional[str] = None
    hint: Optional[str] = None
    step_count: int = 0


class SQLState(BaseModel):
    task_name: str
    current_step: int
    max_steps: int
    done: bool
    total_reward: float
    broken_query: str
    schema_info: str
