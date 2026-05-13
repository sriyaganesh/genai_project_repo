def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    if b == 0:
        return "Error: Division by zero"
    return a / b

def calculator():
    print("Basic Calculator")
    print("Operations: +, -, *, /")

    while True:
        print("\nEnter 'q' to quit")
        a = input("Enter first number: ")
        if a.lower() == 'q':
            break

        op = input("Enter operator (+, -, *, /): ")
        if op.lower() == 'q':
            break

        b = input("Enter second number: ")
        if b.lower() == 'q':
            break

        try:
            a, b = float(a), float(b)
        except ValueError:
            print("Invalid input. Please enter numbers.")
            continue

        if op == '+':
            print(f"Result: {add(a, b)}")
        elif op == '-':
            print(f"Result: {subtract(a, b)}")
        elif op == '*':
            print(f"Result: {multiply(a, b)}")
        elif op == '/':
            print(f"Result: {divide(a, b)}")
        else:
            print("Invalid operator.")

calculator()
