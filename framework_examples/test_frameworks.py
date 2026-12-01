import unittest
from fastapi.testclient import TestClient
from .common import DEVICES, find_device
from .fastapi_app import app as fastapi_app
from .flask_app import app as flask_app

class FrameworkTests(unittest.TestCase):
    def setUp(self):
        self.flask = flask_app.test_client()
        self.api = TestClient(fastapi_app)

    def tearDown(self):
        self.api.close()

    def test_shared_lookup_returns_copy(self):
        copy = find_device(1)
        copy["serial"] = "changed"
        self.assertEqual(DEVICES[0]["serial"], "T-01")
        self.assertIsNone(find_device(999))

    def test_flask_html(self):
        result = self.flask.get("/")
        self.assertEqual(result.status_code, 200)
        self.assertIn("Датчик температури", result.get_data(as_text=True))
        self.assertIn("/devices/1", result.get_data(as_text=True))

    def test_two_frameworks_same_device(self):
        self.assertEqual(self.flask.get("/devices/1").json,
                         self.api.get("/devices/1").json())

    def test_missing_device(self):
        self.assertEqual(self.flask.get("/devices/999").status_code, 404)
        self.assertEqual(self.api.get("/devices/999").status_code, 404)

    def test_type_validation(self):
        self.assertEqual(self.api.get("/devices/wrong").status_code, 422)
        self.assertEqual(self.flask.get("/devices/wrong").status_code, 404)

    def test_rejected_mutation(self):
        self.assertEqual(self.api.post("/devices").status_code, 405)
        self.assertEqual(self.flask.post("/").status_code, 405)

    def test_openapi_schema(self):
        result = self.api.get("/openapi.json")
        self.assertEqual(result.status_code, 200)
        self.assertIn("/devices/{device_id}", result.json()["paths"])

if __name__ == "__main__":
    unittest.main()
