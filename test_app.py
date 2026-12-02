import os
import tempfile
import unittest

import app as food_app


class FoodOrderAppTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        food_app.DB_PATH = self.db_path
        food_app.init_db()
        food_app.app.config["TESTING"] = True
        self.client = food_app.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_home_and_static_assets(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        for item in food_app.MENU_ITEMS:
            self.assertIn(item["name"], body)
            img_resp = self.client.get(f"/static/{item['image']}")
            self.assertEqual(img_resp.status_code, 200)
            img_resp.close()

        css_resp = self.client.get("/static/css/style.css")
        self.assertEqual(css_resp.status_code, 200)
        css_resp.close()

    def test_category_and_search_filter(self):
        resp = self.client.get("/?category=Pizza")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("Crispy Artisan Pepperoni Pizza", body)
        self.assertNotIn("Classic Smash Cheeseburger", body)

        resp = self.client.get("/?q=Lava")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("Warm Chocolate Lava Cake", body)
        self.assertNotIn("Iced Berry Mint Lemonade", body)

    def test_cart_and_checkout_flow(self):
        # Add item 1
        resp = self.client.post("/add_to_cart/1", data={"quantity": 1}, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Classic Smash Cheeseburger", resp.get_data(as_text=True))

        # Increment item 1
        resp = self.client.post("/update_cart/1", data={"action": "inc"}, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Subtotal (2 items)", resp.get_data(as_text=True))

        # Checkout
        resp = self.client.post(
            "/checkout",
            data={
                "customer_name": "Alex Rivera",
                "phone": "555-0199",
                "address": "742 Evergreen Terrace",
                "payment_method": "Card on Delivery",
                "notes": "Leave at door",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("Order Confirmed!", body)
        self.assertIn("Alex Rivera", body)

        # Verify orders page
        orders_resp = self.client.get("/orders")
        self.assertEqual(orders_resp.status_code, 200)
        self.assertIn("Alex Rivera", orders_resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
