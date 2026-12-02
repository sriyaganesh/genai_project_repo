
# Student Grade Manager
# File name: assignment2_grade_manager.py
# Run with:  python assignment2_grade_manager.py

# Store student details
students = []


# Function to calculate grade
def get_grade(mark):
    if mark >= 90:
        return "A"
    elif mark >= 80:
        return "B"
    elif mark >= 70:
        return "C"
    elif mark >= 60:
        return "D"
    else:
        return "E"


# Function to add a student
def add_student():
    name = input("Enter student name: ").strip()

    # Validate name
    if not name:
        print("Error: Name cannot be empty!")
        return

    # Get and validate mark
    mark_input = input("Enter student mark (0-100): ").strip()

    try:
        mark = float(mark_input)

        if mark < 0 or mark > 100:
            print("Error: Mark must be between 0 and 100!")
            return

    except ValueError:
        print("Error: Please enter a valid number!")
        return

    # Store student details
    student = {
        "name": name,
        "mark": mark,
        "grade": get_grade(mark)
    }

    students.append(student)

    print(f"Student {name} added successfully!")


# Function to display results
def show_results():

    if not students:
        print("\nNo student records available!")
        return

    print("\n" + "=" * 40)
    print("           STUDENT RESULTS")
    print("=" * 40)

    # Display table headings
    print(f"{'Name':<15}{'Mark':>10}{'Grade':>10}")
    print("-" * 35)

    # Display student records
    for student in students:
        print(
            f"{student['name']:<15}"
            f"{student['mark']:>10.1f}"
            f"{student['grade']:>10}"
        )

    print("-" * 35)

    # Calculate statistics
    marks = [student["mark"] for student in students]

    average = sum(marks) / len(marks)
    highest = max(marks)
    lowest = min(marks)

    print(f"\nAverage : {average:.1f}")
    print(f"Highest : {highest:g}")
    print(f"Lowest  : {lowest:g}")

    print("=" * 40)


# Main menu
def main():

    while True:
        print("\n===== STUDENT GRADE MANAGER =====")
        print("1. Add Student")
        print("2. Show Results")
        print("3. Quit")

        choice = input("Enter your choice (1-3): ").strip()

        if choice == "1":
            add_student()

        elif choice == "2":
            show_results()

        elif choice == "3":
            print("Thank you for using Student Grade Manager!")
            break

        else:
            print("Invalid choice! Please enter 1, 2, or 3.")


# Start the program
if __name__ == "__main__":
    main()
