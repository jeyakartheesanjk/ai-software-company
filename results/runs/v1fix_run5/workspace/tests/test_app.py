import unittest
from app import app, add, subtract, multiply, divide

class TestCalculatorFunctions(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(1, 2), 3)

    def test_subtract(self):
        self.assertEqual(subtract(5, 3), 2)

    def test_multiply(self):
        self.assertEqual(multiply(4, 6), 24)

    def test_divide(self):
        self.assertEqual(divide(10, 2), 5)
        with self.assertRaises(ValueError):
            divide(10, 0)

class TestAPIEndpoints(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        self.app = app.test_client()

    def test_addition(self):
        response = self.app.get('/calculate?operation=add&a=1&b=2')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 3})

    def test_subtraction(self):
        response = self.app.get('/calculate?operation=subtract&a=5&b=3')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 2})

    def test_multiplication(self):
        response = self.app.get('/calculate?operation=multiply&a=4&b=6')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 24})

    def test_division(self):
        response = self.app.get('/calculate?operation=divide&a=10&b=2')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 5})

    def test_invalid_operation(self):
        response = self.app.get('/calculate?operation=modulus&a=10&b=3')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json, {'error': 'Invalid operation'})

    def test_division_by_zero(self):
        response = self.app.get('/calculate?operation=divide&a=10&b=0')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json, {'error': 'Cannot divide by zero'})

if __name__ == '__main__':
    unittest.main()
