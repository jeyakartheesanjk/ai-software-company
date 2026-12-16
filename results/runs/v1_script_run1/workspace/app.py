from flask import Flask, request, jsonify

app = Flask(__name__)

def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        raise ValueError('Cannot divide by zero')
    return a / b

@app.route('/add', methods=['GET'])
def add_route():
    try:
        a = float(request.args.get('a'))
        b = float(request.args.get('b'))
        result = add(a, b)
        return jsonify({'result': result}), 200
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

@app.route('/subtract', methods=['GET'])
def subtract_route():
    try:
        a = float(request.args.get('a'))
        b = float(request.args.get('b'))
        result = subtract(a, b)
        return jsonify({'result': result}), 200
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

@app.route('/multiply', methods=['GET'])
def multiply_route():
    try:
        a = float(request.args.get('a'))
        b = float(request.args.get('b'))
        result = multiply(a, b)
        return jsonify({'result': result}), 200
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

@app.route('/divide', methods=['GET'])
def divide_route():
    try:
        a = float(request.args.get('a'))
        b = float(request.args.get('b'))
        result = divide(a, b)
        return jsonify({'result': result}), 200
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

if __name__ == '__main__':
    app.run(debug=True)