"""Проверки HTTP-контракта FastAPI без повторного моделирования каждой заявки."""

import subprocess
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from azs.api.app import ROOT, SIMULATIONS, create_app
from azs.api.schemas import SimulationResult


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app())
        self.addCleanup(self.client.close)

    def test_static_and_schema(self):
        self.assertEqual(self.client.get("/api/v1/health").json(), {"status": "ok"})
        self.assertIn("window.LOCAL_MODEL = true", self.client.get("/mode.js").text)
        self.assertIn(SIMULATIONS, self.client.get("/openapi.json").json()["paths"])
        self.assertIn("Сеть АЗС", self.client.get("/").text)

    @patch("azs.api.app.calculate")
    def test_input_constraints(self, calculate):
        for bad in [{"rate": 0}, {"seed": True}, {"unknown": 1}, {"delay": 2.5}, {"interval": "9"}]:
            with self.subTest(bad=bad):
                self.assertEqual(self.client.post(SIMULATIONS, json=bad).status_code, 422)
        self.assertEqual(self.client.post(SIMULATIONS, content="{}").status_code, 415)
        self.assertEqual(self.client.post(SIMULATIONS, json={"x": "a" * 1024}).status_code, 413)
        calculate.assert_not_called()

    @patch("azs.api.app.calculate")
    def test_run_and_recovery_after_timeout(self, calculate):
        js = (ROOT / "docs/data.js").read_text(encoding="utf-8")
        sample = SimulationResult.model_validate_json(js.split("=", 1)[1].strip().rstrip(";"))
        calculate.side_effect = [subprocess.TimeoutExpired("simulation", 120), sample]
        self.assertEqual(self.client.post(SIMULATIONS, json={}).status_code, 504)
        response = self.client.post(SIMULATIONS, json={})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(calculate.call_args.args[0], sample.config)
        self.assertTrue(SimulationResult.model_validate_json(response.content) == sample)

    @patch("azs.api.app.calculate")
    def test_overlapping_requests(self, calculate):
        def overlap(params):
            other = self.client.post(SIMULATIONS, json={})
            self.assertEqual(other.status_code, 429)
            raise subprocess.TimeoutExpired("simulation", 120)

        calculate.side_effect = overlap
        self.assertEqual(self.client.post(SIMULATIONS, json={}).status_code, 504)
        calculate.assert_called_once()
