import unittest
from app import add, subtract, multiply, divide

class TestCalculator(unittest.TestCase):
    def test_valid_operations(self):
        self.assertEqual(add(2, 3), 5)
        self.assertEqual(subtract(5, 3), 2)
        self.assertEqual(multiply(4, 5), 20)
        self.assertEqual(divide(10, 2), 5)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            add("a", 3)
        with self.assertRaises(ValueError):
            subtract(5, "b")
        with self.assertRaises(ValueError):
            multiply("x", 5)
        with self.assertRaises(ValueError):
            divide(10, "y")

    def test_division_by_zero(self):
        with self.assertRaises(ValueError):
            divide(10, 0)

if __name__ == '__main__':
    unittest.main()