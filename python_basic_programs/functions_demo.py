# 1. Basic function
def greet():
    print("Hello! Welcome to Python Functions.")


# 2. Function with parameters
def greet_user(name):
    print(f"Hello, {name}!")


# 3. Function with return value
def add(a, b):
    return a + b


# 4. Function with default parameters
def power(base, exp=2):
    return base ** exp


# 5. Function with multiple return values
def min_max(numbers):
    return min(numbers), max(numbers)


# 6. Function with *args (variable positional arguments)
def total(*args):
    print(f"  Numbers received: {args}")
    return sum(args)


# 7. Function with **kwargs (variable keyword arguments)
def display_info(**kwargs):
    for key, value in kwargs.items():
        print(f"  {key}: {value}")


# 8. Function with both *args and **kwargs
def mixed(*args, **kwargs):
    print(f"  Positional: {args}")
    print(f"  Keyword:    {kwargs}")


# 9. Lambda function
square = lambda x: x * x
multiply = lambda x, y: x * y


# 10. Recursive function
def factorial(n):
    if n == 0 or n == 1:
        return 1
    return n * factorial(n - 1)


# 11. Nested function
def outer():
    message = "I am from outer()"

    def inner():
        print(f"  Inner says: '{message}'")

    inner()


# 12. Function as argument (higher-order function)
def apply(func, value):
    return func(value)


# 13. Function returning another function (closure)
def multiplier(factor):
    def multiply_by(n):
        return n * factor
    return multiply_by


if __name__ == "__main__":
    print("=" * 50)
    print("         PYTHON FUNCTIONS DEMO")
    print("=" * 50)

    print("\n1. Basic Function:")
    greet()

    print("\n2. Function with Parameters:")
    name = input("Enter your name: ")
    greet_user(name)

    print("\n3. Function with Return Value:")
    result = add(10, 20)
    print(f"  add(10, 20) = {result}")

    print("\n4. Function with Default Parameters:")
    print(f"  power(3)    = {power(3)}")
    print(f"  power(2, 5) = {power(2, 5)}")

    print("\n5. Multiple Return Values:")
    low, high = min_max([4, 1, 9, 2, 7])
    print(f"  min = {low}, max = {high}")

    print("\n6. *args — Variable Positional Arguments:")
    print(f"  total(1,2,3,4,5) = {total(1, 2, 3, 4, 5)}")

    print("\n7. **kwargs — Variable Keyword Arguments:")
    display_info(name="Bob", age=30, city="New York")

    print("\n8. Mixed *args and **kwargs:")
    mixed(1, 2, 3, language="Python", version=3.11)

    print("\n9. Lambda Functions:")
    print(f"  square(7)       = {square(7)}")
    print(f"  multiply(4, 5)  = {multiply(4, 5)}")

    print("\n10. Recursive Function (Factorial):")
    for n in range(6):
        print(f"  factorial({n}) = {factorial(n)}")

    print("\n11. Nested Function:")
    outer()

    print("\n12. Function as Argument (Higher-Order):")
    print(f"  apply(square, 9) = {apply(square, 9)}")

    print("\n13. Closure — Function Returning Function:")
    double = multiplier(2)
    triple = multiplier(3)
    print(f"  double(10) = {double(10)}")
    print(f"  triple(10) = {triple(10)}")

    print("\n" + "=" * 50)
    print("               DONE")
    print("=" * 50)
