# Student Grade Manager - Streamlit version
# File name: assignment4_grade_app.py
# Run with:  streamlit run assignment4_grade_app.py

import streamlit as st


# Function to calculate grade (same scale as Day 2)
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


st.set_page_config(page_title="Student Grade Manager", page_icon="🎓")
st.title("Student Grade Manager")

# Store student details in session state so they survive reruns
if "students" not in st.session_state:
    st.session_state.students = []


# ---------- Add student form (Name, Mark, Add on one row) ----------
with st.form("add_student_form", clear_on_submit=True, border=False):
    name_col, mark_col, btn_col = st.columns([3, 2, 1], vertical_alignment="bottom")
    name = name_col.text_input("Name")
    # min/max make the widget itself reject marks outside 0-100
    mark = mark_col.number_input("Mark", min_value=0, max_value=100, value=0, step=1)
    submitted = btn_col.form_submit_button("Add")

if submitted:
    name = name.strip()

    # Validate name
    if not name:
        st.error("Error: Name cannot be empty!")
    # Validate mark (defensive check, widget already enforces the range)
    elif mark < 0 or mark > 100:
        st.error("Error: Mark must be between 0 and 100!")
    else:
        st.session_state.students.append(
            {"Name": name, "Mark": mark, "Grade": get_grade(mark)}
        )
        st.success(f"Student {name} added successfully!")


# ---------- Results: table on the left, statistics on the right ----------
students = st.session_state.students

if not students:
    st.info("No student records available!")
else:
    # Calculate statistics
    marks = [student["Mark"] for student in students]
    average = sum(marks) / len(marks)
    highest = max(marks)
    lowest = min(marks)

    table_col, stats_col = st.columns([3, 2])

    with table_col:
        st.dataframe(students, width="stretch", hide_index=True)

    with stats_col:
        avg_col, high_col, low_col = st.columns(3)
        avg_col.metric("Average", f"{average:.1f}")
        high_col.metric("Highest", highest)
        low_col.metric("Lowest", lowest)

    if st.button("Clear All Students"):
        st.session_state.students = []
        st.rerun()
