from unittest.mock import patch
from django.db import DatabaseError
from django.test import TestCase

class HealthTests(TestCase):
    def test_health(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("config.urls.connection.cursor", side_effect=DatabaseError)
    def test_unavailable_database(self, mocked_cursor):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 503)

    def test_health_rejects_post(self):
        self.assertEqual(self.client.post("/api/v1/health/").status_code, 405)
