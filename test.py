import os

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

AI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://kendr.org/v1")
AI_API_KEY = os.getenv("KENDR_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "kendr-intelligent")

if not AI_API_KEY:
    raise RuntimeError("Set KENDR_API_KEY or OPENAI_API_KEY in your .env file.")

client = OpenAI(base_url=AI_BASE_URL, api_key=AI_API_KEY)
resp = client.chat.completions.create(
    model=OPENAI_MODEL,
    messages=[{"role": "user", "content": "Capital of Andhra Prades"}],
)
print(resp.choices[0].message.content)
