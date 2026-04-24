from flask import Flask, request, jsonify

app = Flask(__name__)

# Route 1: Simple HTML response
@app.route("/")
def home():
    return "<h1>Welcome to the Flask Demo!</h1><p>Try <a href='/hello/World'>hello/World</a> or <a href='/add?a=3&b=5'>add?a=3&b=5</a></p>"

# Route 2: URL parameter
@app.route("/hello/<name>")
def hello(name):
    return f"<h2>Hello, {name}!</h2>"

# Route 3: Query string parameters
@app.route("/add")
def add():
    a = request.args.get("a", 0, type=float)
    b = request.args.get("b", 0, type=float)
    return jsonify({"a": a, "b": b, "sum": a + b})

# Route 4: POST request with JSON body
@app.route("/echo", methods=["POST"])
def echo():
    data = request.get_json()
    return jsonify({"you_sent": data})

if __name__ == "__main__":
    app.run(debug=True)
