# Flask Demo App

A minimal Flask application demonstrating four common route patterns: static HTML, URL parameters, query strings, and JSON POST requests.

## Requirements

- Python 3.x
- Flask (`pip install flask`)

## Running the App

```bash
python app.py
```

The server starts at `http://127.0.0.1:5000` with debug mode enabled.

## Routes

### `GET /`
Returns a welcome HTML page with links to the other routes.

### `GET /hello/<name>`
Returns a greeting using the `name` URL segment.

**Example:** `GET /hello/Alice` → `Hello, Alice!`

### `GET /add`
Adds two numbers passed as query parameters `a` and `b`. Both default to `0` if omitted.

**Example:** `GET /add?a=3&b=5` → `{"a": 3.0, "b": 5.0, "sum": 8.0}`

### `POST /echo`
Accepts a JSON body and echoes it back in the response.

**Example:**
```bash
curl -X POST http://127.0.0.1:5000/echo \
     -H "Content-Type: application/json" \
     -d '{"message": "hello"}'
```
Response: `{"you_sent": {"message": "hello"}}`

## Project Structure

```
flask/
├── app.py       # Flask application
└── README.md    # This file
```
