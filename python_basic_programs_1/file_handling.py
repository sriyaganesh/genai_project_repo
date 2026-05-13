FILE = "demo.txt"


def write_file():
    with open(FILE, "w") as f:
        f.write("Line 1: Hello, World!\n")
        f.write("Line 2: Python File Operations.\n")
        f.write("Line 3: Writing to a file.\n")
    print("[WRITE] Content written to file.")


def read_file():
    with open(FILE, "r") as f:
        content = f.read()
    print(f"[READ] Full content:\n{content}")


def read_lines():
    with open(FILE, "r") as f:
        lines = f.readlines()
    print(f"[READLINES] {len(lines)} lines found:")
    for i, line in enumerate(lines, 1):
        print(f"  {i}: {line.rstrip()}")


def read_line_by_line():
    print("[READLINE] Reading one line at a time:")
    with open(FILE, "r") as f:
        while line := f.readline():
            print(f"  >> {line.rstrip()}")


def append_file():
    with open(FILE, "a") as f:
        f.write("Line 4: Appended line.\n")
        f.write("Line 5: Another appended line.\n")
    print("[APPEND] New lines appended to file.")


def read_with_seek():
    with open(FILE, "r") as f:
        f.seek(7)
        print(f"[SEEK] Reading from position 7: '{f.read(13)}'")
        print(f"[TELL] Current position: {f.tell()}")


def overwrite_line():
    with open(FILE, "r") as f:
        lines = f.readlines()
    lines[0] = "Line 1: Updated first line!\n"
    with open(FILE, "w") as f:
        f.writelines(lines)
    print("[UPDATE] First line updated.")


def count_words():
    with open(FILE, "r") as f:
        content = f.read()
    words = content.split()
    print(f"[COUNT] Total words in file: {len(words)}")


def search_in_file(keyword):
    with open(FILE, "r") as f:
        lines = f.readlines()
    matches = [(i + 1, line.rstrip()) for i, line in enumerate(lines) if keyword in line]
    if matches:
        print(f"[SEARCH] '{keyword}' found in {len(matches)} line(s):")
        for lineno, text in matches:
            print(f"  Line {lineno}: {text}")
    else:
        print(f"[SEARCH] '{keyword}' not found.")


if __name__ == "__main__":
    print("=" * 50)
    print("       FILE OPEN OPERATIONS DEMO")
    print("=" * 50)

    write_file()
    print()

    read_file()
    read_lines()
    read_line_by_line()
    print()

    append_file()
    read_file()

    read_with_seek()
    print()

    overwrite_line()
    read_file()

    count_words()
    search_in_file("Appended")

    print("=" * 50)
    print("       DONE")
    print("=" * 50)
