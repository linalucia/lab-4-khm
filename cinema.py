"""Лабораторна №3: кінотеатр, файли, логування, тести, DI та інтерфейси."""

from abc import ABC, abstractmethod
from copy import deepcopy
from datetime import datetime
from uuid import uuid4
import json
import logging
from pathlib import Path


# ІНТЕРФЕЙС: клас Cinema залежить від абстракції, а не від JSON напряму.
class StorageInterface(ABC):
    @abstractmethod
    def load(self):
        """Отримати дані про кінотеатр з джерела даних."""

    @abstractmethod
    def save_results(self, results):
        """Зберегти результати команд."""


# КОНКРЕТНА РЕАЛІЗАЦІЯ інтерфейсу: читання/запис JSON-файлів.
class JSONStorage(StorageInterface):
    def __init__(self, data_path, result_path):
        self.data_path = Path(data_path)
        self.result_path = Path(result_path)

    def load(self):
        with self.data_path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def save_results(self, results):
        self.result_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.result_path.with_suffix(self.result_path.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(results, file, ensure_ascii=False, indent=4)
        temporary.replace(self.result_path)


class Movie:
    def __init__(self, title, duration, genre):
        self.__title = title  # private: інкапсуляція
        self.duration = duration
        self.genre = genre

    @property
    def title(self):
        return self.__title

    def get_info(self):
        return f"{self.title} | {self.genre} | {self.duration} хв."

    def __str__(self):
        return self.get_info()


class Seat:
    def __init__(self, row, number):
        self.row = row
        self.number = number
        self.is_booked = False

    def __str__(self):
        return f"{'X' if self.is_booked else 'O'}({self.row},{self.number})"


# АБСТРАКЦІЯ: зал визначає загальну логіку, але не тип місць.
class Hall(ABC):
    def __init__(self, name, rows, seats_per_row):
        if rows < 1 or seats_per_row < 1:
            raise ValueError("Кількість рядів і місць має бути додатною")
        self.name = name
        self._rows = rows  # protected
        self._seats_per_row = seats_per_row  # protected
        self.__seats = [
            [Seat(i + 1, j + 1) for j in range(seats_per_row)]
            for i in range(rows)
        ]  # private

    @abstractmethod
    def get_seat_type(self):
        """Нащадок повинен описати свій тип місць."""

    def show_seats(self):
        lines = [f"Зал: {self.name} ({self.get_seat_type()})",
                 "O - вільне місце, X - зайняте"]
        for row in self.__seats:
            lines.append(f"Ряд {row[0].row}: " + " ".join(
                "X" if seat.is_booked else "O" for seat in row
            ))
        return "\n".join(lines)

    def book_seat(self, row, number):
        if not (1 <= row <= self._rows and 1 <= number <= self._seats_per_row):
            return False
        seat = self.__seats[row - 1][number - 1]
        if seat.is_booked:
            return False
        seat.is_booked = True
        return True


class StandardHall(Hall):
    def get_seat_type(self):
        return "звичайні крісла"


class VIPHall(Hall):
    def __init__(self, name, rows, sofas_per_row):
        super().__init__(name, rows, sofas_per_row)
        self.__people_per_sofa = 2

    def get_seat_type(self):
        return f"VIP-дивани на {self.__people_per_sofa} особи"


class Session:
    def __init__(self, movie, hall, time, price):
        if price < 0:
            raise ValueError("Ціна квитка не може бути від'ємною")
        self.movie = movie
        self.hall = hall
        self.time = time
        self.price = price

    def __str__(self):
        return f"{self.movie.title} | {self.time} | {self.hall.name} | {self.price} грн"


class Ticket:
    def __init__(self, session, row, seat_number):
        self.session = session
        self.row = row
        self.seat_number = seat_number
        self.price = session.price

    def __str__(self):
        return (f"Квиток: {self.session.movie.title}, час: {self.session.time}, "
                f"ряд {self.row}, місце {self.seat_number}, {self.price} грн")


class FoodItem:
    def __init__(self, name, price):
        if price < 0:
            raise ValueError("Ціна товару не може бути від'ємною")
        self.name = name
        self.price = price

    def __str__(self):
        return f"{self.name} - {self.price} грн"


class Order:
    def __init__(self):
        self.tickets = []
        self.food = []

    def add_ticket(self, ticket):
        self.tickets.append(ticket)

    def add_food(self, food_item, quantity):
        if quantity <= 0:
            raise ValueError("Кількість товарів має бути більшою за нуль")
        self.food.append((food_item, quantity))

    def total_price(self):
        return (sum(ticket.price for ticket in self.tickets) +
                sum(item.price * quantity for item, quantity in self.food))

    def show_order(self):
        lines = ["ЗАМОВЛЕННЯ:"]
        lines += [str(ticket) for ticket in self.tickets]
        lines += [f"{item.name} x{quantity} = {item.price * quantity} грн"
                  for item, quantity in self.food]
        lines.append(f"ЗАГАЛЬНА СУМА: {self.total_price()} грн")
        return "\n".join(lines)


class Cinema:
    # DEPENDENCY INJECTION: готове сховище і логер передаються ззовні.
    def __init__(self, storage: StorageInterface, logger: logging.Logger):
        self.storage = storage
        self.logger = logger
        self.movies = []
        self.halls = []
        self.sessions = []
        self.food_menu = []
        self.order = Order()

    def load_data(self):
        data = self.storage.load()
        self.movies = [Movie(**item) for item in data["movies"]]
        self.halls = []
        for item in data["halls"]:
            hall_type = VIPHall if item["type"] == "vip" else StandardHall
            self.halls.append(hall_type(item["name"], item["rows"], item["seats_per_row"]))
        self.sessions = [
            Session(self.movies[item["movie"]], deepcopy(self.halls[item["hall"]]),
                    item["time"], item["price"])
            for item in data["sessions"]
        ]
        self.food_menu = [FoodItem(**item) for item in data["food"]]
        self.logger.info("Завантажено %d фільмів і %d сеансів з файлу",
                         len(self.movies), len(self.sessions))

    def execute(self, command):
        """Одна команда з файлу: повертає словник з результатом."""
        action = command.get("action")
        try:
            if action == "list_sessions":
                message = "\n".join(f"{i}. {session}" for i, session
                                    in enumerate(self.sessions, 1))
            elif action == "show_seats":
                session = self.sessions[self._index(command["session"], len(self.sessions))]
                message = session.hall.show_seats()
            elif action == "book_ticket":
                session = self.sessions[self._index(command["session"], len(self.sessions))]
                row, seat = command["row"], command["seat"]
                if not session.hall.book_seat(row, seat):
                    raise ValueError("Місце зайняте або не існує")
                ticket = Ticket(session, row, seat)
                self.order.add_ticket(ticket)
                message = str(ticket)
            elif action == "list_food":
                message = "\n".join(f"{i}. {item}" for i, item
                                    in enumerate(self.food_menu, 1))
            elif action == "add_food":
                food = self.food_menu[self._index(command["item"], len(self.food_menu))]
                quantity = command["quantity"]
                self.order.add_food(food, quantity)
                message = f"Додано: {food.name} x{quantity}"
            elif action == "show_order":
                message = self.order.show_order()
            elif action == "checkout":
                if not self.order.tickets and not self.order.food:
                    raise ValueError("Замовлення порожнє")
                completed = {
                    "id": uuid4().hex[:12],
                    "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "tickets": [{"session": self.sessions.index(t.session) + 1,
                                 "movie": t.session.movie.title, "time": t.session.time,
                                 "hall": t.session.hall.name, "row": t.row,
                                 "seat": t.seat_number, "price": t.price}
                                for t in self.order.tickets],
                    "food": [{"name": item.name, "quantity": quantity,
                              "price": item.price, "subtotal": item.price * quantity}
                             for item, quantity in self.order.food],
                    "order": self.order.show_order(),
                    "total_price": self.order.total_price()
                }
                self.order = Order()
                return {"action": action, "success": True,
                        "message": f"Замовлення оформлено! Сума: {completed['total_price']} грн.",
                        "completed_order": completed, "current_order": self.order.show_order()}
            else:
                raise ValueError(f"Невідома команда: {action}")
            self.logger.info("Успішна команда: %s", action)
            return {"action": action, "success": True, "message": message}
        except (ValueError, IndexError, KeyError, TypeError) as error:
            self.logger.warning("Помилка команди %s: %s", action, error)
            return {"action": action, "success": False, "message": str(error)}

    @staticmethod
    def _index(number, length):
        # У JSON нумеруємо з 1, як у старому меню кінотеатру.
        if type(number) is not int or not 1 <= number <= length:
            raise ValueError("Неправильний номер")
        return number - 1

    def run_commands(self, commands):
        results = [self.execute(command) for command in commands]
        report = {"results": results, "order": self.order.show_order(),
                  "total_price": self.order.total_price()}
        self.storage.save_results(report)
        self.logger.info("Результати записано у файл")
        return report
