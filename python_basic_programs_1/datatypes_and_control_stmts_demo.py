# ============================================================
#           PYTHON DATATYPES AND CONTROL STATEMENTS
# ============================================================


# ─────────────────────────────────────────
#  SECTION 1: DATATYPES
# ─────────────────────────────────────────

def demo_datatypes():
    print("=" * 50)
    print("         PYTHON DATATYPES")
    print("=" * 50)

    # 1. Integer
    age = 25
    print(f"\n[int]     age = {age}, type = {type(age)}")

    # 2. Float
    price = 99.99
    print(f"[float]   price = {price}, type = {type(price)}")

    # 3. Complex
    z = 3 + 4j
    print(f"[complex] z = {z}, type = {type(z)}")

    # 4. String
    name = "Python"
    print(f"[str]     name = '{name}', length = {len(name)}, type = {type(name)}")
    print(f"          Uppercase: {name.upper()}, Reversed: {name[::-1]}")

    # 5. Boolean
    is_active = True
    print(f"[bool]    is_active = {is_active}, type = {type(is_active)}")
    print(f"          10 > 5 = {10 > 5}, 3 == 4 = {3 == 4}")

    # 6. List (ordered, mutable)
    fruits = ["apple", "banana", "cherry"]
    fruits.append("mango")
    print(f"\n[list]    fruits = {fruits}")
    print(f"          First: {fruits[0]}, Last: {fruits[-1]}")
    fruits.remove("banana")
    print(f"          After remove('banana'): {fruits}")

    # 7. Tuple (ordered, immutable)
    coordinates = (10.5, 20.3, 30.1)
    print(f"\n[tuple]   coordinates = {coordinates}")
    print(f"          Second element: {coordinates[1]}")

    # 8. Set (unordered, unique)
    colors = {"red", "blue", "green", "red", "blue"}
    print(f"\n[set]     colors = {colors}  (duplicates removed)")
    colors.add("yellow")
    print(f"          After add('yellow'): {colors}")

    # 9. Dictionary (key-value pairs)
    student = {"name": "Alice", "age": 22, "grade": "A"}
    print(f"\n[dict]    student = {student}")
    print(f"          Name: {student['name']}, Grade: {student['grade']}")
    student["age"] = 23
    print(f"          After update age: {student}")

    # 10. None
    result = None
    print(f"\n[None]    result = {result}, type = {type(result)}")

    # Type conversion
    print("\n[TYPE CONVERSION]")
    print(f"  int('42')     = {int('42')}")
    print(f"  float(10)     = {float(10)}")
    print(f"  str(3.14)     = '{str(3.14)}'")
    print(f"  list((1,2,3)) = {list((1, 2, 3))}")
    print(f"  bool(0)       = {bool(0)}, bool(1) = {bool(1)}")


# ─────────────────────────────────────────
#  SECTION 2: CONTROL STATEMENTS
# ─────────────────────────────────────────

def demo_control_statements():
    print("\n" + "=" * 50)
    print("       CONTROL STATEMENTS")
    print("=" * 50)

    # 1. if / elif / else
    print("\n[if / elif / else]")
    score = int(input("  Enter your score (0-100): "))
    if score >= 90:
        print("  Grade: A")
    elif score >= 75:
        print("  Grade: B")
    elif score >= 60:
        print("  Grade: C")
    elif score >= 40:
        print("  Grade: D")
    else:
        print("  Grade: F")

    # 2. for loop
    print("\n[for loop] Iterating over a list:")
    animals = ["cat", "dog", "bird"]
    for animal in animals:
        print(f"  Animal: {animal}")

    # 3. for loop with range
    print("\n[for + range] Squares from 1 to 5:")
    for i in range(1, 6):
        print(f"  {i}² = {i ** 2}")

    # 4. while loop
    print("\n[while loop] Countdown:")
    count = 5
    while count > 0:
        print(f"  {count}...")
        count -= 1
    print("  Go!")

    # 5. break
    print("\n[break] Stop loop when 'orange' is found:")
    fruits = ["apple", "banana", "orange", "grape"]
    for fruit in fruits:
        if fruit == "orange":
            print(f"  Found '{fruit}'! Stopping.")
            break
        print(f"  Checking: {fruit}")

    # 6. continue
    print("\n[continue] Skip even numbers:")
    for num in range(1, 9):
        if num % 2 == 0:
            continue
        print(f"  Odd: {num}")

    # 7. pass
    print("\n[pass] Placeholder in loop:")
    for i in range(3):
        pass
    print("  Loop with pass completed silently.")

    # 8. Nested loops
    print("\n[nested loops] Multiplication table (1-3):")
    for i in range(1, 4):
        for j in range(1, 4):
            print(f"  {i} x {j} = {i * j}")

    # 9. Loop with else
    print("\n[for...else] Search for number 7:")
    numbers = [1, 3, 5, 9]
    for n in numbers:
        if n == 7:
            print("  Found 7!")
            break
    else:
        print("  7 not found in the list.")

    # 10. match statement (Python 3.10+)
    print("\n[match] Day type checker:")
    day = input("  Enter a day (e.g. Monday): ").strip().capitalize()
    match day:
        case "Saturday" | "Sunday":
            print(f"  {day} is a Weekend.")
        case "Monday" | "Tuesday" | "Wednesday" | "Thursday" | "Friday":
            print(f"  {day} is a Weekday.")
        case _:
            print(f"  '{day}' is not a valid day.")


if __name__ == "__main__":
    demo_datatypes()
    demo_control_statements()
    print("\n" + "=" * 50)
    print("               DONE")
    print("=" * 50)
