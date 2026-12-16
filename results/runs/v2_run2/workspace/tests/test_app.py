import unittest
from io import BytesIO
from app import CalculatorAPI

class TestCalculatorAPI(unittest.TestCase):
    def setUp(self):
        self.api = CalculatorAPI()
        self.api.rfile = BytesIO(b'')
        self.api.wfile = BytesIO()

    def test_add(self):
        self.api.path = '/add?a=10&b=5'
        self.api.do_GET()
        self.assertEqual(self.api.wfile.getvalue().decode(), json.dumps({'result': 15}))

    def test_subtract(self):
        self.api.path = '/subtract?a=10&b=5'
        self.api.do_GET()
        self.assertEqual(self.api.wfile.getvalue().decode(), json.dumps({'result': 5}))

    def test_multiply(self):
        self.api.path = '/multiply?a=10&b=5'
        self.api.do_GET()
        self.assertEqual(self.api.wfile.getvalue().decode(), json.dumps({'result': 50}))

    def test_divide(self):
        self.api.path = '/divide?a=10&b=5'
        self.api.do_GET()
        self.assertEqual(self.api.wfile.getvalue().decode(), json.dumps({'result': 2}))

    def test_divide_by_zero(self):
        self.api.path = '/divide?a=10&b=0'
        self.api.do_GET()
        self.assertIn('Division by zero is not allowed', self.api.wfile.getvalue().decode())

if __name__ == '__main__':
    unittest.main()
