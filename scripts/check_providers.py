import httpx

from finlysai.config import get_settings


def check_gemini() -> None:
    settings = get_settings()
    key = settings.gemini_api_key.get_secret_value()

    print("\nGEMINI")

    if not key:
        print("API key missing")
        return

    try:
        response = httpx.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            headers={"x-goog-api-key": key},
            params={"pageSize": 100},
            timeout=20,
        )

        if response.status_code != 200:
            print(f"HTTP status: {response.status_code}")
            return

        models = response.json().get("models", [])

        for model in models:
            name = model.get("name", "")
            methods = model.get("supportedGenerationMethods", [])

            if "flash" in name and "generateContent" in methods:
                print(name.removeprefix("models/"))

        print("Gemini API connection successful")

    except (httpx.HTTPError, ValueError) as exc:
        print(f"Gemini unavailable: {type(exc).__name__}")


def check_groq() -> None:
    settings = get_settings()
    key = settings.groq_api_key.get_secret_value()

    print("\nGROQ")

    if not key:
        print("API key missing")
        return

    try:
        response = httpx.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=20,
        )

        if response.status_code != 200:
            print(f"HTTP status: {response.status_code}")
            return

        for model in response.json().get("data", []):
            if model.get("active", True):
                print(model["id"])

        print("Groq API connection successful")

    except (httpx.HTTPError, ValueError) as exc:
        print(f"Groq unavailable: {type(exc).__name__}")


if __name__ == "__main__":
    check_gemini()
    check_groq()
