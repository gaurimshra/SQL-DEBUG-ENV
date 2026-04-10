import asyncio
import unittest

from fastapi.testclient import TestClient

from app import app
from env.env import SQLDebugEnv
from env.models import SQLAction
from env.tasks import TASKS, grade


class SQLDebugEnvTests(unittest.TestCase):
    def test_expected_queries_finish_each_task(self):
        async def run_checks():
            for task_name in TASKS:
                env = SQLDebugEnv(task_name)
                await env.reset()
                _, reward, done, info = await env.step(SQLAction(query=env.task["expected_query"]))
                self.assertTrue(done)
                self.assertGreaterEqual(reward, 0.8)
                self.assertEqual(info["grader_score"], 1.0)
                self.assertEqual(info["best_score_so_far"], 1.0)

        asyncio.run(run_checks())

    def test_broken_queries_do_not_get_perfect_score(self):
        for task_name, task in TASKS.items():
            score, _ = grade(task_name, task["broken_query"])
            self.assertLess(score, 1.0)


class APITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_reset_rejects_unknown_task(self):
        response = self.client.post("/reset", json={"task_name": "unknown_task"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "Unknown task: unknown_task")

    def test_step_happy_path(self):
        self.client.post("/reset", json={"task_name": "easy_syntax_fix"})
        response = self.client.post(
            "/step",
            json={
                "task_name": "easy_syntax_fix",
                "query": "SELECT name, age, email FROM users WHERE age > 25 AND city = 'New York'",
            },
        )
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(payload["done"])
        self.assertEqual(payload["info"]["grader_score"], 1.0)

    def test_tasks_endpoint_lists_all_benchmark_tasks(self):
        response = self.client.get("/tasks")
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(payload["tasks"]), len(TASKS))


if __name__ == "__main__":
    unittest.main()
