# Python Basic Programs

A collection of beginner-friendly Python programs covering core concepts such as datatypes, control statements, functions, file handling, and basic arithmetic operations.

---

## Table of Contents

- [calculator.py](#calculatorpy)
- [datatypes\_and\_control\_stmts\_demo.py](#datatypes_and_control_stmts_demopy)
- [functions\_demo.py](#functions_demopy)
- [file\_handling.py](#file_handlingpy)

---

## calculator.py

A simple interactive command-line calculator that supports the four basic arithmetic operations.

### Features

| Function | Description |
|---|---|
| `add(a, b)` | Returns the sum of two numbers |
| `subtract(a, b)` | Returns the difference of two numbers |
| `multiply(a, b)` | Returns the product of two numbers |
| `divide(a, b)` | Returns the quotient; handles division by zero gracefully |
| `calculator()` | Interactive loop that takes user input and displays results |

### Concepts Covered

- Functions with return values
- `while` loop for continuous input
- `try / except` for input validation
- `if / elif / else` for operator selection
- Graceful exit using `'q'`

### How to Run

```bash
python calculator.py
```

### Sample Output

```
Basic Calculator
Operations: +, -, *, /

Enter 'q' to quit
Enter first number: 10
Enter operator (+, -, *, /): *
Enter second number: 5
Result: 50.0
```

---

## datatypes_and_control_stmts_demo.py

A comprehensive program to learn Python's built-in data types and control flow statements through practical examples.

### Features

#### Data Types Covered

| Data Type | Example | Description |
|---|---|---|
| `int` | `age = 25` | Whole numbers |
| `float` | `price = 99.99` | Decimal numbers |
| `complex` | `z = 3 + 4j` | Real and imaginary numbers |
| `str` | `name = "Python"` | Text data |
| `bool` | `is_active = True` | True or False values |
| `list` | `["apple", "banana"]` | Ordered, mutable collection |
| `tuple` | `(10.5, 20.3)` | Ordered, immutable collection |
| `set` | `{"red", "blue"}` | Unordered, unique elements |
| `dict` | `{"name": "Alice"}` | Key-value pairs |
| `None` | `result = None` | Represents absence of value |

Also demonstrates **type conversion** between data types.

#### Control Statements Covered

| Statement | Description |
|---|---|
| `if / elif / else` | Grade checker based on user-entered score |
| `for` loop | Iterate over a list of items |
| `for + range()` | Print squares of numbers |
| `while` loop | Countdown from 5 |
| `break` | Stop loop when a condition is met |
| `continue` | Skip even numbers in a loop |
| `pass` | Silent placeholder in a loop |
| Nested loops | Multiplication table (1–3) |
| `for...else` | Search with a fallback message |
| `match` (3.10+) | Weekday vs. weekend checker |

### How to Run

```bash
python datatypes_and_control_stmts_demo.py
```

### Sample Output

```
==================================================
         PYTHON DATATYPES
==================================================

[int]     age = 25, type = <class 'int'>
[float]   price = 99.99, type = <class 'float'>
[str]     name = 'Python', length = 6
...

==================================================
       CONTROL STATEMENTS
==================================================

[if / elif / else]
  Enter your score (0-100): 85
  Grade: B
...
```

---

## functions_demo.py

A detailed program demonstrating the different types and features of Python functions.

### Features

| # | Concept | Description |
|---|---|---|
| 1 | Basic function | No parameters, no return value |
| 2 | Parameters | Accepts user input and passes it as an argument |
| 3 | Return value | Returns the result of a computation |
| 4 | Default parameters | Uses a default value when argument is not provided |
| 5 | Multiple return values | Returns a tuple of `min` and `max` |
| 6 | `*args` | Accepts a variable number of positional arguments |
| 7 | `**kwargs` | Accepts a variable number of keyword arguments |
| 8 | Mixed `*args` + `**kwargs` | Combines both argument types |
| 9 | Lambda functions | Anonymous one-liner functions |
| 10 | Recursion | Calculates factorial using recursive calls |
| 11 | Nested function | Function defined and called inside another function |
| 12 | Higher-order function | Passes a function as an argument to another function |
| 13 | Closure | Returns a function from within another function |

### Concepts Covered

- Function definition and calling
- Scope and enclosure
- Anonymous functions with `lambda`
- Recursion and base cases
- First-class functions in Python

### How to Run

```bash
python functions_demo.py
```

### Sample Output

```
==================================================
         PYTHON FUNCTIONS DEMO
==================================================

1. Basic Function:
Hello! Welcome to Python Functions.

2. Function with Parameters:
  Enter your name: Alice
  Hello, Alice!

10. Recursive Function (Factorial):
  factorial(0) = 1
  factorial(5) = 120
...
```

---

## file_handling.py

A practical program demonstrating various file operations using Python's built-in `open()` function.

### Features

| Function | Description |
|---|---|
| `write_file()` | Opens file in `"w"` mode and writes multiple lines |
| `read_file()` | Opens file in `"r"` mode and reads the full content |
| `read_lines()` | Reads all lines into a list using `readlines()` |
| `read_line_by_line()` | Reads one line at a time using `readline()` in a loop |
| `append_file()` | Opens file in `"a"` mode to add lines without overwriting |
| `read_with_seek()` | Jumps to a byte position using `seek()` and reports position with `tell()` |
| `overwrite_line()` | Reads all lines, modifies a specific line, and rewrites the file |
| `count_words()` | Counts total words in the file |
| `search_in_file(keyword)` | Searches for a keyword and prints all matching lines with line numbers |

### File Modes Used

| Mode | Description |
|---|---|
| `"w"` | Write — creates or overwrites the file |
| `"r"` | Read — reads existing file content |
| `"a"` | Append — adds content without overwriting |
| `"r+"` | Read & Write — allows both operations |

### Concepts Covered

- File open/close using `with` statement (context manager)
- Reading with `read()`, `readlines()`, `readline()`
- Writing with `write()` and `writelines()`
- File pointer control with `seek()` and `tell()`
- Searching and modifying specific lines

### How to Run

```bash
python file_handling.py
```

### Sample Output

```
[WRITE] Content written to file.

[READ] Full content:
Line 1: Hello, World!
Line 2: Python File Operations.
Line 3: Writing to a file.

[APPEND] New lines appended to file.
[SEEK] Reading from position 7: 'Hello, Wor'
[COUNT] Total words in file: 18
[SEARCH] 'Appended' found in 2 line(s):
  Line 4: Line 4: Appended line.
```

---

## Requirements

- Python 3.10 or higher (for `match` statement in `datatypes_and_control_stmts_demo.py`)
- No external libraries required — uses Python standard library only

---

## Getting Started

```bash
# Clone the repository
git clone <repository-url>

# Navigate to the folder
cd python_basic_programs

# Run any program
python <filename>.py
```

---

## Author

**Srividhya Ganesan**
