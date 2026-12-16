import unittest
from app import CalculatorAPI

class TestCalculatorAPI(unittest.TestCase):
    def test_add(self):
        calculator = CalculatorAPI()
        result = calculator.add({'a': ['5'], 'b': ['3']})
        self.assertEqual(result, json.dumps({'result': 8}))

    def test_subtract(self):
        calculator = CalculatorAPI()
        result = calculator.subtract({'a': ['10'], 'b': ['4']})
        self.assertEqual(result, json.dumps({'result': 6}))

    def test_multiply(self):
        calculator = CalculatorAPI()
        result = calculator.multiply({'a': ['7'], 'b': ['2']})
        self.assertEqual(result, json.dumps({'result': 14}))

    def test_divide(self):
        calculator = CalculatorAPI()
        result = calculator.divide({'a': ['8'], 'b': ['2']})
        self.assertEqual(result, json.dumps({'result': 4}))

    def test_divide_by_zero(self):
        calculator = CalculatorAPI()
        result = calculator.divide({'a': ['5'], 'b': ['0']})
        self.assertIn('Division by zero is not allowed', result)

    def test_invalid_input(self):
        calculator = CalculatorAPI()
        result = calculator.add({'a': ['abc'], 'b': ['3']})
        self.assertIn('Invalid input: abc', result)

if __name__ == '__main__':
    unittest.main()
