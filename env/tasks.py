from typing import Dict, Any, Tuple
from env.database import run_query


# ─────────────────────────────────────────────
# TASK DEFINITIONS
# ─────────────────────────────────────────────

TASKS: Dict[str, Dict[str, Any]] = {

    # ── EASY ──────────────────────────────────
    "easy_syntax_fix": {
        "name": "easy_syntax_fix",
        "difficulty": "easy",
        "description": (
            "Fix the syntax errors in the SQL query below so it runs correctly. "
            "The query is supposed to find all users older than 25 from New York."
        ),
        "broken_query": "SELCT name, age, email FORM users WHER age > 25 AND city = 'New York'",
        "hint": "Look for misspelled SQL keywords (SELECT, FROM, WHERE).",
        "expected_query": "SELECT name, age, email FROM users WHERE age > 25 AND city = 'New York'",
        "max_steps": 5,
    },

    # ── MEDIUM ────────────────────────────────
    "medium_logic_fix": {
        "name": "medium_logic_fix",
        "difficulty": "medium",
        "description": (
            "The query below runs without errors but returns WRONG results. "
            "Fix it to correctly calculate the total revenue from ONLY completed orders."
        ),
        "broken_query": "SELECT SUM(amount) AS total_revenue FROM orders",
        "hint": "The query is missing a condition to filter by order status.",
        "expected_query": "SELECT SUM(amount) AS total_revenue FROM orders WHERE status = 'completed'",
        "max_steps": 6,
    },

    # ── HARD ──────────────────────────────────
    "hard_optimization": {
        "name": "hard_optimization",
        "difficulty": "hard",
        "description": (
            "The query below is inefficient and uses a slow subquery. "
            "Rewrite it using a proper JOIN to find each user's name and their "
            "total number of completed orders, ordered by order count descending. "
            "Only include users who have at least 1 completed order."
        ),
        "broken_query": (
            "SELECT name, "
            "(SELECT COUNT(*) FROM orders WHERE orders.user_id = users.id AND status = 'completed') AS order_count "
            "FROM users "
            "WHERE (SELECT COUNT(*) FROM orders WHERE orders.user_id = users.id AND status = 'completed') > 0"
        ),
        "hint": "Use JOIN + GROUP BY + HAVING + ORDER BY instead of correlated subqueries.",
        "expected_query": (
            "SELECT users.name, COUNT(orders.id) AS order_count "
            "FROM users "
            "JOIN orders ON users.id = orders.user_id "
            "WHERE orders.status = 'completed' "
            "GROUP BY users.id, users.name "
            "HAVING COUNT(orders.id) > 0 "
            "ORDER BY order_count DESC"
        ),
        "max_steps": 8,
    },
}


# ─────────────────────────────────────────────
# GRADERS
# ─────────────────────────────────────────────

def grade_easy(submitted_query: str, task: Dict) -> Tuple[float, str]:
    """
    Easy grader: run submitted query and expected query,
    compare results. Score 1.0 if identical, 0.5 if runs
    without error, 0.0 if crashes.
    """
    success, result, error = run_query(submitted_query)

    if not success:
        return 0.0, f"Query failed: {error}"

    _, expected_result, _ = run_query(task["expected_query"])

    if result == expected_result:
        return 1.0, "Perfect! Query returns correct results."
    elif result is not None and len(result) > 0:
        return 0.5, "Query runs but results don't match expected output."
    else:
        return 0.2, "Query runs but returned empty or unexpected results."


def grade_medium(submitted_query: str, task: Dict) -> Tuple[float, str]:
    """
    Medium grader: check correctness of results + partial credit
    for having the WHERE clause.
    """
    success, result, error = run_query(submitted_query)

    if not success:
        return 0.0, f"Query failed: {error}"

    _, expected_result, _ = run_query(task["expected_query"])

    score = 0.0
    feedback_parts = []

    # 0.6 for correct result
    if result == expected_result:
        score += 0.6
        feedback_parts.append("Correct result value.")
    else:
        # partial: at least a number was returned
        if result and result[0].get("total_revenue") is not None:
            score += 0.2
            feedback_parts.append("Returns a number but it's incorrect (missing filter?).")

    # 0.2 for using WHERE
    if "where" in submitted_query.lower():
        score += 0.2
        feedback_parts.append("Uses WHERE clause.")

    # 0.2 for filtering by status
    if "status" in submitted_query.lower() and "completed" in submitted_query.lower():
        score += 0.2
        feedback_parts.append("Filters by status = 'completed'.")

    return min(score, 1.0), " ".join(feedback_parts)


def grade_hard(submitted_query: str, task: Dict) -> Tuple[float, str]:
    """
    Hard grader: correctness + structure quality (JOIN, GROUP BY, ORDER BY).
    """
    success, result, error = run_query(submitted_query)

    if not success:
        return 0.0, f"Query failed: {error}"

    _, expected_result, _ = run_query(task["expected_query"])

    score = 0.0
    feedback_parts = []
    q_lower = submitted_query.lower()

    # 0.4 for correct results
    if result == expected_result:
        score += 0.4
        feedback_parts.append("Results are correct!")
    elif result and len(result) > 0:
        score += 0.15
        feedback_parts.append("Returns some results but not fully correct.")

    # 0.2 for using JOIN
    if "join" in q_lower:
        score += 0.2
        feedback_parts.append("Uses JOIN.")

    # 0.2 for GROUP BY
    if "group by" in q_lower:
        score += 0.2
        feedback_parts.append("Uses GROUP BY.")

    # 0.1 for ORDER BY
    if "order by" in q_lower:
        score += 0.1
        feedback_parts.append("Uses ORDER BY.")

    # 0.1 for HAVING or WHERE with completed
    if "having" in q_lower or ("where" in q_lower and "completed" in q_lower):
        score += 0.1
        feedback_parts.append("Properly filters completed orders.")

    return min(score, 1.0), " ".join(feedback_parts)


GRADERS = {
    "easy_syntax_fix":   grade_easy,
    "medium_logic_fix":  grade_medium,
    "hard_optimization": grade_hard,
}


def grade(task_name: str, submitted_query: str) -> Tuple[float, str]:
    task = TASKS[task_name]
    grader = GRADERS[task_name]
    return grader(submitted_query, task)
