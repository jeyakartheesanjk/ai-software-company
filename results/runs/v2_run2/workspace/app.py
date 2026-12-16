from http.server import BaseHTTPRequestHandler, HTTPServer, SimpleHTTPRequestHandler
import json

class CalculatorAPI(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/add':
            self.handle_add()
        elif self.path == '/subtract':
            self.handle_subtract()
        elif self.path == '/multiply':
            self.handle_multiply()
        elif self.path == '/divide':
            self.handle_divide()
        else:
            self.send_error(404, 'Not Found')

    def handle_add(self):
        try:
            params = self.parse_query_params()
            result = float(params['a']) + float(params['b'])
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'result': result}).encode())
        except Exception as e:
            self.send_error(400, str(e))

    def handle_subtract(self):
        try:
            params = self.parse_query_params()
            result = float(params['a']) - float(params['b'])
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'result': result}).encode())
        except Exception as e:
            self.send_error(400, str(e))

    def handle_multiply(self):
        try:
            params = self.parse_query_params()
            result = float(params['a']) * float(params['b'])
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'result': result}).encode())
        except Exception as e:
            self.send_error(400, str(e))

    def handle_divide(self):
        try:
            params = self.parse_query_params()
            if float(params['b']) == 0:
                raise ValueError('Division by zero is not allowed')
            result = float(params['a']) / float(params['b'])
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'result': result}).encode())
        except Exception as e:
            self.send_error(400, str(e))

    def parse_query_params(self):
        query_string = self.path.split('?')[1]
        params = {}
        for param in query_string.split('&'):
            key, value = param.split('=')
            params[key] = value
        return params

if __name__ == '__main__':
    server_address = ('', 8000)
    httpd = HTTPServer(server_address, CalculatorAPI)
    print('Starting server on port 8000...')
    httpd.serve_forever()
