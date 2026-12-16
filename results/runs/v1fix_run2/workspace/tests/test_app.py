import unittest
from relative.path import app

class TestCalculatorAPI(unittest.TestCase):
    def test_add(self):
        response = app.test_client().post('/add', json={'a': 5, 'b': 3})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 8})

    def test_subtract(self):
        response = app.test_client().post('/subtract', json={'a': 10, 'b': 4})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 6})

    def test_multiply(self):
        response = app.test_client().post('/multiply', json={'a': 7, 'b': 8})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 56})

    def test_divide(self):
        response = app.test_client().post('/divide', json={'a': 15, 'b': 3})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'result': 5})

    def test_missing_parameters(self):
        response = app.test_client().post('/add', json={})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json, {'error': 'Missing parameters'})

    def test_invalid_input(self):
        response = app.test_client().post('/add', json={'a': 'five', 'b': 3})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json, {'error': 'Invalid input'}),

    def test_divide_by_zero(self):
        response = app.test_client().post('/divide', json={'a': 10, 'b': 0})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json, {'error': 'Cannot divide by zero'})

if __name__ == '__main__':
    unittest.main()
