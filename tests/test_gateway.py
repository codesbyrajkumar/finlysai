import httpx
import pytest

from finlysai.ai.budget import BudgetExceededError, RequestBudget
from finlysai.ai.gateway import GatewayUnavailableError, LLMGateway
from finlysai.config import Settings


@pytest.fixture(autouse=True)
def disable_real_audit(monkeypatch):
    monkeypatch.setattr(
        "finlysai.ai.gateway.write_audit",
        lambda **kwargs: None,
    )


@pytest.fixture
def settings():
    return Settings(
        gemini_api_key="test",
        groq_api_key="test",
        openrouter_api_key="test",
        gemini_model="test-gemini",
        groq_model="test-groq",
        openrouter_model="openrouter/free",
        provider_order="gemini,groq,openrouter",
    )


def fake_response(request):
    return httpx.Response(
        200,
        json={
            "model": "test-model",
            "choices": [{"message": {"content": "READY"}}],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 2,
            },
        },
    )


def test_budget():
    budget = RequestBudget(limit=2)

    assert budget.consume() == 1
    assert budget.consume() == 2
    assert budget.remaining == 0

    with pytest.raises(BudgetExceededError):
        budget.consume()


def test_invalid_budget():
    with pytest.raises(ValueError):
        RequestBudget(limit=7)


def test_groq_success(settings):
    settings = settings.model_copy(update={"provider_order": "groq"})

    transport = httpx.MockTransport(fake_response)

    with httpx.Client(transport=transport) as client:
        gateway = LLMGateway(settings, client)
        budget = RequestBudget()

        result = gateway.complete("System", "User", budget)

        assert result.provider == "groq"
        assert result.text == "READY"
        assert result.input_tokens == 10
        assert result.attempts == 1


def test_gemini_success(settings):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "READY"}]}}],
                "usageMetadata": {
                    "promptTokenCount": 10,
                    "candidatesTokenCount": 2,
                },
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = LLMGateway(settings, client).complete(
            "System", "User", RequestBudget()
        )

        assert result.provider == "gemini"
        assert result.text == "READY"


def test_fallback_to_groq(settings):
    def handler(request):
        if "googleapis.com" in request.url.host:
            return httpx.Response(429)

        return fake_response(request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        budget = RequestBudget()

        result = LLMGateway(settings, client).complete("System", "User", budget)

        assert result.provider == "groq"
        assert budget.attempts == 2


def test_fallback_to_openrouter(settings):
    def handler(request):
        if request.url.host != "openrouter.ai":
            return httpx.Response(503)

        return fake_response(request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = LLMGateway(settings, client).complete(
            "System", "User", RequestBudget()
        )

        assert result.provider == "openrouter"
        assert result.attempts == 3


def test_paid_openrouter_prohibited(settings):
    settings = settings.model_copy(
        update={
            "provider_order": "openrouter",
            "openrouter_model": "paid-model",
        }
    )

    budget = RequestBudget()

    with (
        httpx.Client(transport=httpx.MockTransport(fake_response)) as client,
        pytest.raises(GatewayUnavailableError),
    ):
        LLMGateway(settings, client).complete("System", "User", budget)

    assert budget.attempts == 0


def test_budget_prevents_fallback(settings):
    def handler(request):
        return httpx.Response(429)

    budget = RequestBudget(limit=1)

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(BudgetExceededError),
    ):
        LLMGateway(settings, client).complete("System", "User", budget)

    assert budget.attempts == 1


def test_all_providers_fail(settings):
    def handler(request):
        return httpx.Response(503)

    budget = RequestBudget()

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(GatewayUnavailableError),
    ):
        LLMGateway(settings, client).complete("System", "User", budget)

    assert budget.attempts == 3


def test_invalid_provider(settings):
    settings = settings.model_copy(update={"provider_order": "unknown"})

    with pytest.raises(ValueError):
        LLMGateway(settings)
