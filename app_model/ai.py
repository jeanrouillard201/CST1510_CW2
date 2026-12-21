import os

import streamlit as st
from google import genai
from google.genai import errors, types

MODEL = "gemini-3.8-flash"
BACKUP_MODEL = "gemini-3.5-flash-lite"


def get_api_key():
    """Read the key from Streamlit secrets, otherwise from the environment."""
    try:
        return st.secrets["GEMINI_API_KEY"]
    except (KeyError, FileNotFoundError):
        return os.getenv("GEMINI_API_KEY")


def ask_ai(df, messages):
    """Send the data and chat history to Gemini, return text."""
    api_key = get_api_key()
    if not api_key:
        return "Missing key: add GEMINI_API_KEY to .streamlit/secrets.toml."

    instructions = (
        "You are a data assistant for a COVID-19 dashboard. "
        "Answer using only the CSV data below. If the answer is not in it, say so. "
        "Reply in the language of the question.\n\n"
        + df.to_csv(index=False)
    )

    # Gemini calls "model" what Streamlit calls "assistant"
    contents = [
        types.Content(
            role="model" if m["role"] == "assistant" else "user",
            parts=[types.Part(text=m["content"])],
        )
        for m in messages
    ]

    error = None
    with genai.Client(api_key=api_key) as client:
        for model in (MODEL, BACKUP_MODEL):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=types.GenerateContentConfig(system_instruction=instructions),
                )
                return response.text or "Gemini returned no text."
            except errors.ServerError as e:  # 503 overloaded: try the backup model
                error = e
            except Exception as e:  # invalid key, quota, network...
                return f"Gemini error: {e}"
    return f"Gemini is busy, try again in a few minutes. ({error})"