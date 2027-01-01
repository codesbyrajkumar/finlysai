from time import perf_counter

from langchain_openrouter import ChatOpenRouter

from finlysai.config import get_settings


def main() -> None:
    settings = get_settings()
    key = settings.openrouter_api_key.get_secret_value()
    model = settings.openrouter_model

    if not key:
        raise SystemExit("OpenRouter API key missing")

    if model != "openrouter/free" and not model.endswith(":free"):
        raise SystemExit("Paid OpenRouter models are prohibited")

    client = ChatOpenRouter(
        model=model,
        api_key=key,
        temperature=0,
        max_tokens=64,
        max_retries=0,
        timeout=30,
    )

    start = perf_counter()

    response = client.invoke("Reply with only the word READY")

    latency = perf_counter() - start

    print("Provider: OpenRouter")
    print(f"Requested model: {model}")
    print(f"Response: {response.content}")
    print(f"Latency: {latency:.3f}s")
    print("OpenRouter inference successful")


if __name__ == "__main__":
    main()
