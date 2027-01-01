from finlysai.ai.budget import BudgetExceededError, RequestBudget
from finlysai.ai.gateway import GatewayUnavailableError, LLMGateway
from finlysai.config import get_settings


def main():
    settings = get_settings()

    for provider in ("gemini", "groq", "openrouter"):
        print("=" * 55)
        print(provider.upper())
        print("=" * 55)

        configuration = settings.model_copy(update={"provider_order": provider})

        gateway = LLMGateway(configuration)
        budget = RequestBudget(limit=1)

        try:
            result = gateway.complete(
                system="Follow the requested response format.",
                user="Respond with only the word READY.",
                budget=budget,
                agent="provider_check",
            )

            print("Provider:", result.provider)
            print("Model:", result.model)
            print("Response:", result.text)
            print("Latency:", result.latency_ms, "ms")
            print("Input tokens:", result.input_tokens)
            print("Output tokens:", result.output_tokens)
            print("Status: READY")

        except (
            GatewayUnavailableError,
            BudgetExceededError,
        ) as exc:
            print("Status:", type(exc).__name__)

        print("Requests consumed:", budget.attempts)


if __name__ == "__main__":
    main()
