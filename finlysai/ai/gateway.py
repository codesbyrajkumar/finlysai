from dataclasses import dataclass
from time import perf_counter
from urllib.parse import quote

import httpx
from langchain_core.prompts import ChatPromptTemplate

from finlysai.ai.budget import RequestBudget
from finlysai.config import Settings, get_settings
from finlysai.services.audit import write_audit


class GatewayUnavailableError(RuntimeError):
    pass


class ProviderResponseError(RuntimeError):
    pass


@dataclass(frozen=True)
class GatewayResult:
    provider: str
    model: str
    text: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    attempts: int


PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", "{system}"),
        ("human", "{user}"),
    ]
)


class LLMGateway:
    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
    ):
        self.settings = settings or get_settings()
        self.client = client

        self.order = list(
            dict.fromkeys(
                provider.strip().lower()
                for provider in self.settings.provider_order.split(",")
                if provider.strip()
            )
        )

        if not self.order or not set(self.order).issubset(
            {"gemini", "groq", "openrouter"}
        ):
            raise ValueError("Invalid provider order")

    def _configuration(self, provider: str):
        if provider == "gemini":
            return (
                self.settings.gemini_api_key.get_secret_value(),
                self.settings.gemini_model,
            )

        if provider == "groq":
            return (
                self.settings.groq_api_key.get_secret_value(),
                self.settings.groq_model,
            )

        return (
            self.settings.openrouter_api_key.get_secret_value(),
            self.settings.openrouter_model,
        )

    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        timeout = httpx.Timeout(20.0, connect=5.0)

        if self.client is not None:
            response = self.client.post(
                url,
                headers=headers,
                json=payload,
                timeout=timeout,
            )
        else:
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    url,
                    headers=headers,
                    json=payload,
                )

        response.raise_for_status()
        return response.json()

    def _invoke_gemini(
        self,
        model: str,
        key: str,
        system: str,
        user: str,
    ) -> tuple[str, str, int, int]:
        model_id = quote(
            model.removeprefix("models/"),
            safe="",
        )

        data = self._post(
            "https://generativelanguage.googleapis.com/"
            f"v1beta/models/{model_id}:generateContent",
            {"x-goog-api-key": key},
            {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": user}],
                    }
                ],
                "generationConfig": {
                    "temperature": 0,
                    "maxOutputTokens": 1024,
                },
            },
        )

        parts = data["candidates"][0]["content"]["parts"]

        text = "\n".join(
            part["text"]
            for part in parts
            if "text" in part and not part.get("thought", False)
        )

        usage = data.get("usageMetadata", {})

        return (
            text,
            data.get("modelVersion", model),
            usage.get("promptTokenCount", 0),
            usage.get("candidatesTokenCount", 0),
        )

    def _invoke_compatible(
        self,
        provider: str,
        model: str,
        key: str,
        system: str,
        user: str,
    ) -> tuple[str, str, int, int]:
        urls = {
            "groq": "https://api.groq.com/openai/v1/chat/completions",
            "openrouter": "https://openrouter.ai/api/v1/chat/completions",
        }

        data = self._post(
            urls[provider],
            {"Authorization": f"Bearer {key}"},
            {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": 0,
                "max_tokens": 1024,
            },
        )

        usage = data.get("usage", {})

        return (
            data["choices"][0]["message"]["content"],
            data.get("model", model),
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
        )

    def complete(
        self,
        system: str,
        user: str,
        budget: RequestBudget,
        session_id: str | None = None,
        thread_id: str | None = None,
        agent: str = "gateway",
    ) -> GatewayResult:
        messages = PROMPT.format_messages(
            system=system,
            user=user,
        )

        system_text = str(messages[0].content)
        user_text = str(messages[1].content)

        for provider in self.order:
            key, model = self._configuration(provider)

            if not key or not model:
                continue

            if provider == "openrouter" and not (
                model == "openrouter/free" or model.endswith(":free")
            ):
                continue

            attempt = budget.consume()
            started = perf_counter()

            audit_context = {
                "session_id": session_id,
                "thread_id": thread_id,
                "agent": agent,
                "provider": provider,
            }

            write_audit(
                event_type="LLM_REQUEST",
                status="STARTED",
                details={
                    "model": model,
                    "attempt": attempt,
                },
                **audit_context,
            )

            try:
                if provider == "gemini":
                    result = self._invoke_gemini(model, key, system_text, user_text)
                else:
                    result = self._invoke_compatible(
                        provider, model, key, system_text, user_text
                    )

                text, actual_model, input_tokens, output_tokens = result

                if not isinstance(text, str) or not text.strip():
                    raise ProviderResponseError("Empty provider response")

            except (
                httpx.HTTPError,
                ValueError,
                KeyError,
                IndexError,
                TypeError,
                ProviderResponseError,
            ) as exc:
                write_audit(
                    event_type="LLM_REQUEST",
                    status="FAILED",
                    details={
                        "model": model,
                        "attempt": attempt,
                    },
                    latency_ms=round((perf_counter() - started) * 1000, 2),
                    error_category=type(exc).__name__,
                    **audit_context,
                )

                continue

            latency = round((perf_counter() - started) * 1000, 2)

            write_audit(
                event_type="LLM_REQUEST",
                status="SUCCESS",
                details={
                    "model": actual_model,
                    "attempt": attempt,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                },
                latency_ms=latency,
                **audit_context,
            )

            return GatewayResult(
                provider=provider,
                model=actual_model,
                text=text.strip(),
                latency_ms=latency,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                attempts=budget.attempts,
            )

        raise GatewayUnavailableError(
            "No configured permitted provider returned a response"
        )
