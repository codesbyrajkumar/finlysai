set -eu

uv sync --locked

mkdir -p data/models/minilm

if [ ! -s data/models/minilm/model.onnx ]; then
    curl -fL --retry 3 \
      https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model.onnx \
      -o data/models/minilm/model.onnx.part

    mv data/models/minilm/model.onnx.part \
      data/models/minilm/model.onnx
fi

if [ ! -s data/models/minilm/tokenizer.json ]; then
    curl -fL --retry 3 \
      https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/tokenizer.json \
      -o data/models/minilm/tokenizer.json.part

    mv data/models/minilm/tokenizer.json.part \
      data/models/minilm/tokenizer.json
fi

if [ ! -f .env ]; then
    cp .env.example .env
    chmod 600 .env
fi

if [ ! -f data/runtime/mindbank.duckdb ]; then
    uv run python -m scripts.generate_data
fi

if [ ! -f data/policies/01_transaction_monitoring.txt ]; then
    uv run python -m scripts.seed_policies
fi

uv run python -m scripts.setup_model
uv run python -m finlysai.rag.ingestion

echo "FinlysAI initialization completed"
