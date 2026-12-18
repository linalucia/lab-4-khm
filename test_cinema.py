"""Юніт-тести. Запуск: python -m unittest -v"""
import logging
import unittest
from cinema import Cinema, Hall, Movie, Order, Session, StandardHall, VIPHall, StorageInterface


class FakeStorage(StorageInterface):
    """Тестова заміна файлового сховища: демонстрація DI."""
    def __init__(self):
        self.saved = None

    def load(self):
        return {
            "movies": [{"title": "Тест", "duration": 100, "genre": "Комедія"}],
            "halls": [{"name": "VIP", "type": "vip", "rows": 1, "seats_per_row": 2}],
            "sessions": [{"movie": 0, "hall": 0, "time": "12:00", "price": 150}],
            "food": [{"name": "Попкорн", "price": 40}],
        }

    def save_results(self, results):
        self.saved = results


class CinemaTests(unittest.TestCase):
    def setUp(self):
        self.storage = FakeStorage()
        self.cinema = Cinema(self.storage, logging.getLogger("test_cinema"))
        self.cinema.load_data()

    def test_private_title_property(self):
        movie = Movie("Тест", 100, "Комедія")
        self.assertEqual(movie.title, "Тест")
        with self.assertRaises(AttributeError):
            movie.title = "Інша назва"

    def test_vip_hall_type(self):
        self.assertIn("дивани", self.cinema.halls[0].get_seat_type())

    def test_abstract_hall_cannot_be_created(self):
        with self.assertRaises(TypeError):
            Hall("Зал", 1, 2)

    def test_booking_success(self):
        result = self.cinema.execute({"action": "book_ticket", "session": 1, "row": 1, "seat": 1})
        self.assertTrue(result["success"])
        self.assertEqual(len(self.cinema.order.tickets), 1)

    def test_double_booking_failure(self):
        command = {"action": "book_ticket", "session": 1, "row": 1, "seat": 1}
        self.cinema.execute(command)
        second = self.cinema.execute(command)
        self.assertFalse(second["success"])
        self.assertEqual(len(self.cinema.order.tickets), 1)

    def test_out_of_range_seat(self):
        result = self.cinema.execute({"action": "book_ticket", "session": 1, "row": 5, "seat": 1})
        self.assertFalse(result["success"])

    def test_total_price(self):
        self.cinema.execute({"action": "book_ticket", "session": 1, "row": 1, "seat": 1})
        self.cinema.execute({"action": "add_food", "item": 1, "quantity": 2})
        self.assertEqual(self.cinema.order.total_price(), 230)

    def test_negative_quantity(self):
        result = self.cinema.execute({"action": "add_food", "item": 1, "quantity": -2})
        self.assertFalse(result["success"])
        self.assertEqual(self.cinema.order.total_price(), 0)

    def test_checkout_resets_order_and_preserves_booked_seat(self):
        command = {"action": "book_ticket", "session": 1, "row": 1, "seat": 1}
        self.cinema.execute(command)
        self.cinema.execute({"action": "add_food", "item": 1, "quantity": 2})
        result = self.cinema.execute({"action": "checkout"})
        self.assertTrue(result["success"])
        self.assertEqual(result["completed_order"]["total_price"], 230)
        self.assertEqual(self.cinema.order.total_price(), 0)
        self.assertFalse(self.cinema.execute(command)["success"])
        self.assertTrue(self.cinema.execute({**command, "seat": 2})["success"])

    def test_empty_checkout(self):
        self.assertFalse(self.cinema.execute({"action": "checkout"})["success"])

    def test_injected_storage_saves_results(self):
        report = self.cinema.run_commands([{"action": "list_sessions"}])
        self.assertEqual(self.storage.saved, report)
        self.assertTrue(report["results"][0]["success"])


if __name__ == "__main__":
    unittest.main()
