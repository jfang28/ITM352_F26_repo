import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).resolve().parent / ".env")
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"]
)
MODEL = "openrouter/free" # or a specific free model from OpenRouter's catalog https://openrouter.ai/models?variant=free

review = "Stayed 3 nights at the Kailua Beach Inn. Room was spotless and staff were great, but parking cost $25 a night which felt like a ripoff. 4 stars."
response = client.chat.completions.create(
    model=MODEL,
    messages=[
    {"role": "user", "content": f"What rating did this customer give, and what did they complain about?\n\n{review}"}
])
print(response.choices[0].message.content)