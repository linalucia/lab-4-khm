"""Вебсервер кінотеатру. Запуск: python app.py."""
import json
import logging
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from cinema import Cinema, JSONStorage

FOLDER = Path(__file__).resolve().parent
logging.basicConfig(filename=FOLDER / 'cinema.log', level=logging.INFO,
                    format='%(asctime)s | %(levelname)s | %(message)s', encoding='utf-8')
cinema = Cinema(JSONStorage(FOLDER / 'catalog.json', FOLDER / 'results.json'),
                logging.getLogger('cinema.web'))
cinema.load_data()
results = []
completed_orders = []
# Відновлюємо лише оформлені покупки; незавершений кошик не відновлюється.
if cinema.storage.result_path.exists():
    previous = json.loads(cinema.storage.result_path.read_text(encoding='utf-8'))
    completed_orders = previous.get('completed_orders', [])
    for completed in completed_orders:
        for ticket in completed['tickets']:
            session = cinema.sessions[cinema._index(ticket['session'], len(cinema.sessions))]
            session.hall.book_seat(ticket['row'], ticket['seat'])

class Handler(BaseHTTPRequestHandler):
    def send_data(self, data, content_type, status=200):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, data, status=200):
        self.send_data(json.dumps(data, ensure_ascii=False).encode('utf-8'),
                       'application/json; charset=utf-8', status)

    def do_GET(self):
        files = {'/': ('index.html', 'text/html'),
                 '/style.css': ('style.css', 'text/css'),
                 '/script.js': ('script.js', 'text/javascript')}
        path = urlsplit(self.path).path
        if path not in files:
            self.send_error(404)
            return
        name, kind = files[path]
        self.send_data((FOLDER / 'web' / name).read_bytes(), kind + '; charset=utf-8')

    def do_POST(self):
        if self.path != '/api/command':
            self.send_error(404)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 8192:
                raise ValueError('Неправильний розмір запиту')
            command = json.loads(self.rfile.read(size))
            if not isinstance(command, dict):
                raise ValueError('Очікується JSON-об’єкт')
            for field in ('session', 'row', 'seat', 'item', 'quantity'):
                if field in command and type(command[field]) is not int:
                    raise ValueError(f'{field}: потрібне ціле число')
        except (ValueError, UnicodeError) as error:
            self.send_json({'success': False, 'message': str(error)}, 400)
            return
        # Уся бізнес-логіка виконується на сервері через готовий клас Cinema.
        previous_order = cinema.order
        result = cinema.execute(command)
        completed = result.get('completed_order')
        if completed:
            completed_orders.append(completed)
        results.append(result)
        report = {'results': results, 'order': cinema.order.show_order(),
                  'total_price': cinema.order.total_price(),
                  'completed_orders': completed_orders}
        try:
            cinema.storage.save_results(report)
        except OSError:
            if completed:
                cinema.order = previous_order
                completed_orders.pop()
                results.pop()
            cinema.logger.exception('Не вдалося записати results.json')
            self.send_json({'success': False, 'message': 'Помилка запису результатів; перевірте стан замовлення.'}, 500)
            return
        if completed:
            cinema.logger.info('Оформлено замовлення %s | %s', completed['id'],
                               completed['order'].replace('\n', ' | '))
        self.send_json(result, 200 if result['success'] else 400)

if __name__ == '__main__':
    with HTTPServer(('127.0.0.1', 8000), Handler) as server:
        print('Кінотеатр: http://127.0.0.1:8000', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print('\nСервер зупинено.')
