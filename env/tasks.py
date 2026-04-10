from typing import Any, Dict, List, Tuple

from env.database import run_query


TaskDef = Dict[str, Any]


TASKS: Dict[str, TaskDef] = {
    "easy_syntax_fix": {
        "name": "easy_syntax_fix",
        "difficulty": "easy",
        "description": (
            "Fix the SQL syntax errors so the query runs correctly. "
            "It should return all users older than 25 who live in New York."
        ),
        "broken_query": "SELCT name, age, email FORM users WHER age > 25 AND city = 'New York'",
        "hint": "Look for misspelled SQL keywords such as SELECT, FROM, and WHERE.",
        "expected_query": "SELECT name, age, email FROM users WHERE age > 25 AND city = 'New York'",
        "max_steps": 5,
    },
    "medium_logic_fix": {
        "name": "medium_logic_fix",
        "difficulty": "medium",
        "description": (
            "The query runs, but it returns the wrong business metric. "
            "Fix it so it returns total revenue from completed orders only."
        ),
        "broken_query": "SELECT SUM(amount) AS total_revenue FROM orders",
        "hint": "The query needs to filter the orders before summing revenue.",
        "expected_query": "SELECT SUM(amount) AS total_revenue FROM orders WHERE status = 'completed'",
        "max_steps": 6,
    },
    "medium_join_fix": {
        "name": "medium_join_fix",
        "difficulty": "medium",
        "description": (
            "A reporting query is missing the join condition between users and orders. "
            "Fix it so it returns each Chicago customer's name and the amount for their completed orders."
        ),
        "broken_query": (
            "SELECT users.name, orders.amount "
            "FROM users, orders "
            "WHERE users.city = 'Chicago' AND orders.status = 'completed'"
        ),
        "hint": "This is a Cartesian product bug. Join users.id to orders.user_id.",
        "expected_query": (
            "SELECT users.name, orders.amount "
            "FROM users "
            "JOIN orders ON users.id = orders.user_id "
            "WHERE users.city = 'Chicago' AND orders.status = 'completed' "
            "ORDER BY users.name, orders.amount"
        ),
        "max_steps": 6,
    },
    "hard_optimization": {
        "name": "hard_optimization",
        "difficulty": "hard",
        "description": (
            "The query uses correlated subqueries and is inefficient. "
            "Rewrite it using a join to return each user's name and their number of completed orders, "
            "ordered by order count descending. Include only users with at least one completed order."
        ),
        "broken_query": (
            "SELECT name, "
            "(SELECT COUNT(*) FROM orders WHERE orders.user_id = users.id AND status = 'completed') AS order_count "
            "FROM users "
            "WHERE (SELECT COUNT(*) FROM orders WHERE orders.user_id = users.id AND status = 'completed') > 0"
        ),
        "hint": "Use JOIN + GROUP BY + HAVING + ORDER BY instead of repeated correlated subqueries.",
        "expected_query": (
            "SELECT users.name, COUNT(orders.id) AS order_count "
            "FROM users "
            "JOIN orders ON users.id = orders.user_id "
            "WHERE orders.status = 'completed' "
            "GROUP BY users.id, users.name "
            "HAVING COUNT(orders.id) > 0 "
            "ORDER BY order_count DESC, users.name ASC"
        ),
        "max_steps": 8,
    },
    "hard_window_ranking": {
        "name": "hard_window_ranking",
        "difficulty": "hard",
        "description": (
            "Fix and optimize the analytics query so it ranks users by completed-order revenue within each city. "
            "Return city, user_name, completed_revenue, and revenue_rank. Only include users with completed revenue."
        ),
        "broken_query": (
            "SELECT city, name AS user_name, SUM(amount) AS completed_revenue, "
            "RANK() OVER (PARTITON BY city ORDER BY SUM(amount) DESC) AS revenue_rank "
            "FROM users JOIN orders ON users.id = orders.user_id "
            "WHERE status = 'completed' "
            "GROUP BY city"
        ),
        "hint": (
            "The window clause has a typo and the GROUP BY is incomplete. "
            "Group by city and user, then rank revenue within each city."
        ),
        "expected_query": (
            "SELECT users.city, users.name AS user_name, SUM(orders.amount) AS completed_revenue, "
            "RANK() OVER (PARTITION BY users.city ORDER BY SUM(orders.amount) DESC) AS revenue_rank "
            "FROM users "
            "JOIN orders ON users.id = orders.user_id "
            "WHERE orders.status = 'completed' "
            "GROUP BY users.city, users.name "
            "HAVING SUM(orders.amount) > 0 "
            "ORDER BY users.city, revenue_rank, users.name"
        ),
        "max_steps": 8,
    },
}


def _query_features(submitted_query: str) -> str:
    return submitted_query.lower()


def _run_expected(task: TaskDef) -> List[Dict[str, Any]]:
    success, result, error = run_query(task["expected_query"])
    if not success:
        raise RuntimeError(f"Expected query failed for task {task['name']}: {error}")
    return result


def _score_result_match(
    submitted_result: List[Dict[str, Any]],
    expected_result: List[Dict[str, Any]],
    weight: float,
    feedback_parts: List[str],
) -> float:
    if submitted_result == expected_result:
        feedback_parts.append("Returned the expected result set.")
        return weight
    if submitted_result:
        feedback_parts.append("Query runs but result set differs from expected output.")
        return round(weight * 0.35, 4)
    feedback_parts.append("Query runs but returned an empty result set.")
    return 0.0


def _score_keywords(
    query_lower: str,
    checks: List[Tuple[str, float, str]],
    feedback_parts: List[str],
) -> float:
    score = 0.0
    for token, weight, feedback in checks:
        if token in query_lower:
            score += weight
            feedback_parts.append(feedback)
    return score


def grade_easy(submitted_query: str, task: TaskDef) -> Tuple[float, str]:
    success, result, error = run_query(submitted_query)
    if not success:
        return 0.0, f"Query failed: {error}"

    expected_result = _run_expected(task)
    query_lower = _query_features(submitted_query)
    feedback_parts: List[str] = []
    score = _score_result_match(result, expected_result, 0.7, feedback_parts)
    score += _score_keywords(
        query_lower,
        [
            ("select", 0.1, "Uses SELECT."),
            ("from users", 0.1, "Queries the correct table."),
            ("where", 0.1, "Uses a WHERE filter."),
        ],
        feedback_parts,
    )
    return round(min(score, 1.0), 4), " ".join(feedback_parts)


def grade_medium_logic(submitted_query: str, task: TaskDef) -> Tuple[float, str]:
    success, result, error = run_query(submitted_query)
    if not success:
        return 0.0, f"Query failed: {error}"

    expected_result = _run_expected(task)
    query_lower = _query_features(submitted_query)
    feedback_parts: List[str] = []
    score = _score_result_match(result, expected_result, 0.6, feedback_parts)
    score += _score_keywords(
        query_lower,
        [
            ("where", 0.15, "Uses a WHERE clause."),
            ("status", 0.15, "References order status."),
            ("completed", 0.1, "Filters to completed orders."),
        ],
        feedback_parts,
    )
    return round(min(score, 1.0), 4), " ".join(feedback_parts)


def grade_medium_join(submitted_query: str, task: TaskDef) -> Tuple[float, str]:
    success, result, error = run_query(submitted_query)
    if not success:
        return 0.0, f"Query failed: {error}"

    expected_result = _run_expected(task)
    query_lower = _query_features(submitted_query)
    feedback_parts: List[str] = []
    score = _score_result_match(result, expected_result, 0.55, feedback_parts)

    if " join " in f" {query_lower} ":
        score += 0.2
        feedback_parts.append("Uses an explicit JOIN.")
    if "users.id = orders.user_id" in query_lower or "orders.user_id = users.id" in query_lower:
        score += 0.15
        feedback_parts.append("Includes the correct join predicate.")
    if "chicago" in query_lower and "completed" in query_lower:
        score += 0.1
        feedback_parts.append("Applies both business filters.")

    return round(min(score, 1.0), 4), " ".join(feedback_parts)


def grade_hard_optimization(submitted_query: str, task: TaskDef) -> Tuple[float, str]:
    success, result, error = run_query(submitted_query)
    if not success:
        return 0.0, f"Query failed: {error}"

    expected_result = _run_expected(task)
    query_lower = _query_features(submitted_query)
    feedback_parts: List[str] = []
    score = _score_result_match(result, expected_result, 0.45, feedback_parts)
    score += _score_keywords(
        query_lower,
        [
            ("join", 0.2, "Uses JOIN."),
            ("group by", 0.15, "Uses GROUP BY."),
            ("order by", 0.1, "Uses ORDER BY."),
            ("having", 0.1, "Uses HAVING to filter aggregated rows."),
        ],
        feedback_parts,
    )
    if "select count(*) from orders" in query_lower:
        score = max(0.0, score - 0.15)
        feedback_parts.append("Still contains a correlated subquery pattern.")
    return round(min(score, 1.0), 4), " ".join(feedback_parts)


def grade_hard_window(submitted_query: str, task: TaskDef) -> Tuple[float, str]:
    success, result, error = run_query(submitted_query)
    if not success:
        return 0.0, f"Query failed: {error}"

    expected_result = _run_expected(task)
    query_lower = _query_features(submitted_query)
    feedback_parts: List[str] = []
    score = _score_result_match(result, expected_result, 0.45, feedback_parts)
    score += _score_keywords(
        query_lower,
        [
            ("rank() over", 0.2, "Uses a window ranking function."),
            ("partition by", 0.1, "Partitions ranks by city."),
            ("group by", 0.1, "Aggregates per user and city."),
            ("sum(", 0.1, "Computes completed revenue."),
            ("order by", 0.05, "Orders the final output deterministically."),
        ],
        feedback_parts,
    )
    return round(min(score, 1.0), 4), " ".join(feedback_parts)


GRADERS = {
    "easy_syntax_fix": grade_easy,
    "medium_logic_fix": grade_medium_logic,
    "medium_join_fix": grade_medium_join,
    "hard_optimization": grade_hard_optimization,
    "hard_window_ranking": grade_hard_window,
}


def grade(task_name: str, submitted_query: str) -> Tuple[float, str]:
    task = TASKS[task_name]
    grader = GRADERS[task_name]
    return grader(submitted_query, task)
