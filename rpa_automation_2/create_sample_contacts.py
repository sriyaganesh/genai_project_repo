"""Run once to generate a sample contacts.xlsx for testing."""
import pandas as pd

data = {
    "Name": ["Alice Johnson", "Bob Smith", "Carol Williams"],
    "Phone": ["+919876543210", "+14155552671", "+447911123456"],
    "Custom Message": [
        "",                                         # uses DEFAULT_MESSAGE
        "Hey Bob! Welcome aboard. Great to have you here!",
        "",                                         # uses DEFAULT_MESSAGE
    ],
}

df = pd.DataFrame(data)
df.to_excel("contacts.xlsx", index=False)
print("contacts.xlsx created successfully.")
