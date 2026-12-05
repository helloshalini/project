def friendly_error(e) -> str:
    """Turn raw API errors into messages a student can understand."""
    msg = str(e)
    low = msg.lower()
    if "429" in msg or "quota" in low or "resource_exhausted" in low or "rate limit" in low:
        return "Free API limit reached. Wait about a minute and try again."
    if "api key" in low or "403" in msg or "401" in msg or "permission" in low:
        return "API key problem. Check that .env has GEMINI_API_KEY and restart the app."
    if "404" in msg and "model" in low:
        return "The AI model is not available. Change GEMINI_MODEL in .env and restart the app."
    if "503" in msg or "overloaded" in low or "unavailable" in low:
        return "Gemini is busy right now. Try again in a moment."
    if "timeout" in low or "connect" in low or "network" in low:
        return "Network problem. Check your internet connection and try again."
    return msg