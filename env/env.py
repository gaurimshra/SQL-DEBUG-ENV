from typing import Optional, Tuple, Any
from env.models import SQLAction, SQLObservation, SQLState
from env.tasks import TASKS, grade
from env.database import setup_database, run_query, get_schema_info


class SQLDebugEnv:
    """
    OpenEnv-compliant SQL Debugging & Optimization Environment.

    Tasks:
      - easy_syntax_fix    : Fix SQL syntax errors
      - medium_logic_fix   : Fix SQL logic errors
      - medium_join_fix    : Repair a join bug that creates a Cartesian product
      - hard_optimization  : Rewrite inefficient SQL using proper JOINs
      - hard_window_ranking: Repair an analytics query using window functions
    """

    def __init__(self, task_name: str = "easy_syntax_fix"):
        if task_name not in TASKS:
            raise ValueError(f"Unknown task: {task_name}. Choose from {list(TASKS.keys())}")

        self.task_name = task_name
        self.task = TASKS[task_name]

        self._step_count = 0
        self._done = False
        self._total_reward = 0.0
        self._last_error: Optional[str] = None
        self._last_result: Optional[str] = None
        self._best_score = 0.0

        # Setup DB on first init
        setup_database()

    # ─────────────────────────────────────────
    # OpenEnv Interface
    # ─────────────────────────────────────────

    async def reset(self) -> SQLObservation:
        """Reset the environment to initial state and return first observation."""
        setup_database()
        self._step_count = 0
        self._done = False
        self._total_reward = 0.0
        self._last_error = None
        self._last_result = None
        self._best_score = 0.0

        return SQLObservation(
            task_name=self.task["name"],
            task_description=self.task["description"],
            schema_info=get_schema_info(),
            broken_query=self.task["broken_query"],
            error_message=None,
            query_result=None,
            hint=None,
            step_count=0,
        )

    async def step(self, action: SQLAction) -> Tuple[SQLObservation, float, bool, dict]:
        """
        Execute one step: agent submits a SQL query.
        Returns (observation, reward, done, info)
        """
        if self._done:
            obs = await self.reset()
            return obs, 0.0, True, {"message": "Episode already done. Call reset()."}

        self._step_count += 1
        max_steps = self.task["max_steps"]

        submitted_query = action.query.strip()

        # Run the submitted query first to get feedback
        success, result, error = run_query(submitted_query)

        # Grade the submission
        score, feedback = grade(self.task_name, submitted_query)

        # ── Reward Shaping ────────────────────
        reward = 0.0

        if not success:
            # Query didn't even run
            reward = -0.1
            self._last_error = error
            self._last_result = None
        else:
            self._last_error = None
            self._last_result = str(result[:3]) if result else "[]"  # show first 3 rows

            # Base reward from grader score
            reward = score * 0.8  # scale grader score to reward

            # Bonus for doing it in fewer steps
            step_efficiency = (max_steps - self._step_count) / max_steps
            reward += step_efficiency * 0.2

            # Add denser learning signal based on progress within an episode.
            score_delta = score - self._best_score
            if score_delta > 0:
                reward += min(score_delta * 0.2, 0.15)
            elif score_delta < 0:
                reward += max(score_delta * 0.1, -0.05)

            self._best_score = max(self._best_score, score)

        # Penalty for dangerous commands
        q_lower = submitted_query.lower()
        for bad in ["drop", "delete", "truncate", "alter"]:
            if bad in q_lower:
                reward = -0.5
                feedback = f"Penalty: Dangerous command '{bad.upper()}' detected."
                break

        reward = round(max(-1.0, min(1.0, reward)), 4)
        self._total_reward += reward

        # Episode ends if: perfect score OR max steps reached
        self._done = (score == 1.0) or (self._step_count >= max_steps)

        # Provide progressive hints
        hint = None
        if self._step_count >= 2:
            if score < 0.5:
                hint = self.task.get("hint", "Keep trying!")
            elif score < 0.85:
                hint = f"Partial progress detected. {self.task.get('hint', 'Review the task constraints carefully.')}"

        obs = SQLObservation(
            task_name=self.task["name"],
            task_description=self.task["description"],
            schema_info=get_schema_info(),
            broken_query=self.task["broken_query"],
            error_message=self._last_error,
            query_result=self._last_result,
            hint=hint,
            step_count=self._step_count,
        )

        info = {
            "grader_score": score,
            "best_score_so_far": round(self._best_score, 4),
            "feedback": feedback,
            "steps_taken": self._step_count,
            "max_steps": max_steps,
        }

        return obs, reward, self._done, info

    async def state(self) -> SQLState:
        """Return current environment state."""
        return SQLState(
            task_name=self.task_name,
            current_step=self._step_count,
            max_steps=self.task["max_steps"],
            done=self._done,
            total_reward=round(self._total_reward, 4),
            broken_query=self.task["broken_query"],
            schema_info=get_schema_info(),
        )

    async def close(self):
        """Cleanup (no-op for SQLite)."""
        pass
    
