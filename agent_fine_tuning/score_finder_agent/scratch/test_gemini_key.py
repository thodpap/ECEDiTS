import google.generativeai as genai

api_key = "AQ.Ab8RN6J1omslkQElVV8XpWp-DtGgEhsUxhYy-KK-u-lZqXk6zg"
genai.configure(api_key=api_key)

try:
    print("Trying models/gemini-3.1-flash-lite...")
    model = genai.GenerativeModel("models/gemini-3.1-flash-lite")
    response = model.generate_content("Say hello!")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")

try:
    print("\nTrying models/gemini-3.1-flash...")
    model = genai.GenerativeModel("models/gemini-3.1-flash")
    response = model.generate_content("Say hello!")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")
