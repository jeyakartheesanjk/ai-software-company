from flask import Flask, request, jsonify

app = Flask(__name__)

def add(num1, num2):
    return num1 + num2

def subtract(num1, num2):
    return num1 - num2

def multiply(num1, num2):
    return num1 * num2

def divide(num1, num2):
    if num2 == 0:
        raise ValueError('Cannot divide by zero')
    return num1 / num2

@app.route('/add', methods=['GET'])
def add_route():
    try:
        num1 = float(request.args.get('num1'))
        num2 = float(request.args.get('num2'))
        result = add(num1, num2)
        return jsonify({'result': result})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

@app.route('/subtract', methods=['GET'])
def subtract_route():
    try:
        num1 = float(request.args.get('num1'))
        num2 = float(request.args.get('num2'))
        result = subtract(num1, num2)
        return jsonify({'result': result})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

@app.route('/multiply', methods=['GET'])
def multiply_route():
    try:
        num1 = float(request.args.get('num1'))
        num2 = float(request.args.get('num2'))
        result = multiply(num1, num2)
        return jsonify({'result': result})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

@app.route('/divide', methods=['GET'])
def divide_route():
    try:
        num1 = float(request.args.get('num1'))
        num2 = float(request.args.get('num2'))
        result = divide(num1, num2)
        return jsonify({'result': result})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

if __name__ == '__main__':
    app.run(debug=True)