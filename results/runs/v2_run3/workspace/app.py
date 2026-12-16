from http.server import BaseHTTPRequestHandler, HTTPServer, SimpleHTTPRequestHandler
import urllib.parse
import json

class CalculatorAPI(SimpleHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split('?')[0]
        params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)

        if path == '/add':
            result = self.add(params)
        elif path == '/subtract':
            result = self.subtract(params)
        elif path == '/multiply':
            result = self.multiply(params)
        elif path == '/divide':
            result = self.divide(params)
        else:
            self.send_error(404, 'Not Found')
            return

        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(result.encode('utf-8'))

    def add(self, params):
        try:
            a = float(params['a'][0])
            b = float(params['b'][0])
            return json.dumps({'result': a + b})
        except (KeyError, ValueError) as e:
            return self.error_response('Invalid input', str(e))

    def subtract(self, params):
        try:
            a = float(params['a'][0])
            b = float(params['b'][0])
            return json.dumps({'result': a - b})
        except (KeyError, ValueError) as e:
            return self.error_response('Invalid input', str(e))

    def multiply(self, params):
        try:
            a = float(params['a'][0])
            b = float(params['b'][0])
            return json.dumps({'result': a * b})
        except (KeyError, ValueError) as e:
            return self.error_response('Invalid input', str(e))

    def divide(self, params):
        try:
            a = float(params['a'][0])
            b = float(params['b'][0])
            if b == 0:
                return json.dumps({'error': 'Division by zero is not allowed'})
            return json.dumps({'result': a / b})
        except (KeyError, ValueError) as e:
            return self.error_response('Invalid input', str(e))

    def error_response(self, message, detail):
        return json.dumps({'error': message, 'detail': detail})

if __name__ == '__main__':
    server_address = ('', 8080)
    httpd = HTTPServer(server_address, CalculatorAPI)
    print('Starting server on port 8080...')
    httpd.serve_forever()
