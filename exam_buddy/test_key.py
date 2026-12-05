import os
from dotenv import load_dotenv
from google import genai

load_dotenv()
key = os.getenv("GEMINI_API_KEY")
print("Key found:", bool(key), "| length:", len(key) if key else 0, "| starts with:", key[:4] if key else None)

client = genai.Client(api_key=key)
try:
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    print("Using model:", model)
    r = client.models.generate_content(model=model, contents="Say hello in one word")
    print("SUCCESS:", r.text)
except Exception as e:
    print("ERROR:", e)