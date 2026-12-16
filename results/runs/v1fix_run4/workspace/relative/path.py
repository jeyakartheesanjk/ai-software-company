from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/add', methods=['POST'])
def add():
    data = request.get_json()
    if 'a' not in data or 'b' not in data:
        return jsonify({'error': 'Missing parameters'}), 400
    try:
        result = data['a'] + data['b']
        return jsonify({'result': result}), 200
    except TypeError:
        return jsonify({'error': 'Invalid input'}), 400

@app.route('/subtract', methods=['POST'])
def subtract():
    data = request.get_json()
    if 'a' not in data or 'b' not in data:
        return jsonify({'error': 'Missing parameters'}), 400
    try:
        result = data['a'] - data['b']
        return jsonify({'result': result}), 200
    except TypeError:
        return jsonify({'error': 'Invalid input'}), 400

@app.route('/multiply', methods=['POST'])
def multiply():
    data = request.get_json()
    if 'a' not in data or 'b' not in data:
        return jsonify({'error': 'Missing parameters'}), 400
    try:
        result = data['a'] * data['b']
        return jsonify({'result': result}), 200
    except TypeError:
        return jsonify({'error': 'Invalid input'}), 400

@app.route('/divide', methods=['POST'])
def divide():
    data = request.get_json()
    if 'a' not in data or 'b' not in data:
        return jsonify({'error': 'Missing parameters'}), 400
    try:
        result = data['a'] / data['b']
        return jsonify({'result': result}), 200
    except ZeroDivisionError:
        return jsonify({'error': 'Cannot divide by zero'}), 400
    except TypeError:
        return jsonify({'error': 'Invalid input'}), 400

if __name__ == '__main__':
    app.run(debug=True)
