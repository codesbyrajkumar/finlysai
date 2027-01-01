FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV UV_NO_CACHE=1
ENV PATH="/app/.venv/bin:$PATH"

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./

RUN uv sync --locked --no-dev --no-install-project

COPY finlysai finlysai
COPY dashboard dashboard
COPY configs configs
COPY .streamlit .streamlit

CMD ["python", "-m", "uvicorn", "finlysai.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
