from flask import Flask, request, jsonify

app = Flask(__name__)

# Dummy data generator for demonstration purposes
def generate_dummy_data(endpoint: str, division: str, time_range: str):
    # Here you can implement logic to fetch or calculate real data
    return {
        "endpoint": endpoint,
        "division": division,
        "time_range": time_range,
        "value": 123  # dummy numeric value; in production, replace with actual data
    }

@app.route('/get_in', methods=['GET'])
def get_in():
    division = request.args.get('division')
    time_range = request.args.get('timeRange')
    if not division or not time_range:
        return jsonify({"error": "Missing parameters: division and timeRange are required."}), 400

    data = generate_dummy_data("get_in", division, time_range)
    return jsonify(data), 200

@app.route('/get_out', methods=['GET'])
def get_out():
    division = request.args.get('division')
    time_range = request.args.get('timeRange')
    if not division or not time_range:
        return jsonify({"error": "Missing parameters: division and timeRange are required."}), 400

    data = generate_dummy_data("get_out", division, time_range)
    return jsonify(data), 200

@app.route('/get_movement', methods=['GET'])
def get_movement():
    division = request.args.get('division')
    time_range = request.args.get('timeRange')
    if not division or not time_range:
        return jsonify({"error": "Missing parameters: division and timeRange are required."}), 400

    data = generate_dummy_data("get_movement", division, time_range)
    return jsonify(data), 200

@app.route('/set_reset_count', methods=['POST'])
def set_reset_count():
    # Using form data for simplicity; JSON payloads can also be used.
    division = request.form.get('division')
    time_range = request.form.get('timeRange')
    if not division or not time_range:
        return jsonify({"error": "Missing parameters: division and timeRange are required."}), 400

    # In a real implementation, reset the count in your datastore here.
    # For now, we'll simulate success.
    return jsonify({
        "message": "Count reset successfully.",
        "division": division,
        "time_range": time_range
    }), 200

if __name__ == '__main__':
    # Enable debug mode for development.
    app.run(host='0.0.0.0', port=5000, debug=True)
