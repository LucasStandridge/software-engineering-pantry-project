import unittest

from backend.app import create_app
from backend.extensions import db

class APITestCase(unittest.TestCase):

    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SUPABASE_URL": "http://supabase.test",
            "SUPABASE_PUBLISHABLE_KEY": "test-key",
        })

        with self.app.app_context():
            db.create_all()

        self.client = self.app.test_client()
        self.client.environ_base["HTTP_AUTHORIZATION"] = "Bearer token-a"

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def post_item(self, name):
        return self.client.post("/api/items", json={"name": name})

    def add_and_get_id(self, name):
        response = self.post_item(name)
        return response.get_json()["item"]["id"]

    def current_items(self):
        return self.client.get("/api/items").get_json()["items"]

class TestItemsRoute(APITestCase):

    def test_get_empty_list(self):
        response = self.client.get("/api/items")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"items": []})

    def test_post_creates_items(self):
        response = self.post_item("milk")
        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertIs(body["created"], True)
        self.assertEqual(body["item"]["quantity"], 1)
        self.assertEqual(len(self.current_items()), 1)

    def test_post_duplicate_merges_returns_200(self):
        base = self.post_item("milk").get_json()
        response = self.post_item("  MilK  ")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["item"]["id"], base["item"]["id"])
        self.assertIs(body["created"], False)
        self.assertEqual(body["item"]["quantity"], 2)
        self.assertEqual(len(self.current_items()), 1)

    def test_bad_input_returns_400_and_no_change(self):
        bad_bodies = [{}, {"name": 123}, {"name": "   "}, {"name": "x" * 111 }]
        for b_body in bad_bodies:
            with self.subTest(body = b_body):
                response = self.client.post("/api/items", json = b_body)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())
        self.assertEqual(self.current_items(), [])

class TestDecrementRoute(APITestCase):

    def test_decrement_returns_new_quantity(self):
        item_id = self.add_and_get_id("milk")
        self.post_item("milk")
        response = self.client.post(f"/api/items/{item_id}/decrement")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"quantity": 1})

    def test_decrement_at_one_removes_item(self):
        item_id = self.add_and_get_id("milk")
        response = self.client.post(f"/api/items/{item_id}/decrement")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"quantity": 0})
        self.assertEqual(self.current_items(), [])

    def test_decrement_unknown_id_returns_404(self):
        response = self.client.post("/api/items/{1}/decrement")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json)

class TestIncrementRoute(APITestCase):

    def test_increment_returns_new_quantity(self):
        item_id = self.add_and_get_id("milk")
        response = self.client.post(f"/api/items/{item_id}/increment")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"quantity": 2})

    def test_increment_unknown_id_returns_404(self):
        response = self.client.post(f"/api/items/{1}/increment")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json)

class TestRemoveRoute(APITestCase):

    def test_remove_item_returns_none(self):
        item_id = self.add_and_get_id("milk")
        response = self.client.delete(f"/api/items/{item_id}/delete")
        self.assertEqual(response.status_code, 204)
        
    def test_remove_item_removes_item(self):
        item_id = self.add_and_get_id("milk")
        response = self.client.delete(f"/api/items/{item_id}/delete")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.current_items(), [])

    def test_remove_unknown_id_returns_404(self):
        response = self.client.delete(f"/api/items/{1}/delete")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json)

class TestToggleCheckedRoute(APITestCase):

    def test_toggle_on_false_turns_true(self):
        item_id = self.add_and_get_id("milk")
        response = self.client.post(f"/api/items/{item_id}/toggle-checked")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"checked_off": True})

    def test_toggling_twice_returns_to_false(self):
        item_id = self.add_and_get_id("milk")
        self.client.post(f"/api/items/{item_id}/toggle-checked")
        response = self.client.post(f"/api/items/{item_id}/toggle-checked")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"checked_off": False})

    def test_toggle_unknown_id_returns_404(self):
        response = self.client.post(f"/api/items/{1}/toggle-checked")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json)

class TestStorageLocationRoute(APITestCase):

    def test_storage_location_is_refrigerator_by_default(self):
        response = self.post_item("milk")
        item = response.get_json()["item"]
        self.assertEqual(item["storage_location"], "Refrigerator")

    def test_updates_location_and_returns_it(self):
        item_id = self.add_and_get_id("milk")
        response = self.client.patch(f"/api/items/{item_id}/storage-location",
                                     json={"location": "pantry"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["storage_location"]["location"], "pantry")

    def test_change_persists(self):
        item_id = self.add_and_get_id("milk")
        self.client.patch(f"/api/items/{item_id}/storage-location",
                          json={"location": "freezer"})
        item = next(i for i in self.current_items() if i["id"] == item_id)
        self.assertEqual(item["storage_location"]["location"], "freezer")

    def test_unknown_item_returns_404(self):
        response = self.client.patch("/api/items/does-not-exist/storage-location",
                                     json={"location": "pantry"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"], "Item not found")

if __name__ == "__main__":
    unittest.main()