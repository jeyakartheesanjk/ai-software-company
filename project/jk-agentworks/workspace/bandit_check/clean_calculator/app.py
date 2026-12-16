"""Standard-library calculator API (http.server)."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

OPS = {"add": lambda a, b: a + b, "subtract": lambda a, b: a - b,
       "multiply": lambda a, b: a * b, "divide": lambda a, b: a / b}


def calculate(op, a, b):
    if op not in OPS:
        raise ValueError(f"unknown operation: {op}")
    try:
        x, y = float(a), float(b)
    except (TypeError, ValueError):
        raise ValueError("a and b must be numbers")
    if op == "divide" and y == 0:
        raise ValueError("division by zero")
    return OPS[op](x, y)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            body, code = {"result": calculate(url.path.strip("/"), q.get("a", [None])[0], q.get("b", [None])[0])}, 200
        except ValueError as e:
            body, code = {"error": str(e)}, 400
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
