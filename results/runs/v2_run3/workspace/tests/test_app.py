import unittest
from app import CalculatorAPI
import json

class TestCalculatorAPI(unittest.TestCase):
    def test_add(self):
        api = CalculatorAPI()
        response = api.add({'a': ['5'], 'b': ['3']})
        data = json.loads(response)
        self.assertEqual(data['result'], 8)

    def test_subtract(self):
        api = CalculatorAPI()
        response = api.subtract({'a': ['10'], 'b': ['4']})
        data = json.loads(response)
        self.assertEqual(data['result'], 6)

    def test_multiply(self):
        api = CalculatorAPI()
        response = api.multiply({'a': ['7'], 'b': ['2']})
        data = json.loads(response)
        self.assertEqual(data['result'], 14)

    def test_divide(self):
        api = CalculatorAPI()
        response = api.divide({'a': ['8'], 'b': ['2']})
        data = json.loads(response)
        self.assertEqual(data['result'], 4)

    def test_divide_by_zero(self):
        api = CalculatorAPI()
        response = api.divide({'a': ['5'], 'b': ['0']})
        data = json.loads(response)
        self.assertIn('error', data)
        self.assertEqual(data['error'], 'Division by zero is not allowed')

    def test_invalid_input(self):
        api = CalculatorAPI()
        response = api.add({'a': ['5'], 'b': ['abc']})
        data = json.loads(response)
        self.assertIn('error', data)
        self.assertIn('Invalid input', data['detail'])

if __name__ == '__main__':
    unittest.main()
