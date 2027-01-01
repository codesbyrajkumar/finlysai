import importlib
import importlib.metadata
import platform
import sys

PACKAGES = {
    "langchain": "langchain",
    "langchain-core": "langchain_core",
    "langchain-google-genai": "langchain_google_genai",
    "langchain-groq": "langchain_groq",
    "langchain-chroma": "langchain_chroma",
    "langchain-text-splitters": "langchain_text_splitters",
    "langgraph": "langgraph.graph",
    "langgraph-checkpoint-sqlite": "langgraph.checkpoint.sqlite",
    "chromadb": "chromadb",
    "onnxruntime": "onnxruntime",
    "tokenizers": "tokenizers",
    "huggingface-hub": "huggingface_hub",
    "numpy": "numpy",
    "pandas": "pandas",
    "duckdb": "duckdb",
    "sqlglot": "sqlglot",
    "fastapi": "fastapi",
    "uvicorn": "uvicorn",
    "streamlit": "streamlit",
    "plotly": "plotly",
    "pydantic": "pydantic",
    "pydantic-settings": "pydantic_settings",
    "pypdf": "pypdf",
    "httpx": "httpx",
    "pyyaml": "yaml",
    "python-dotenv": "dotenv",
    "python-multipart": "python_multipart",
    "pytest": "pytest",
    "ruff": "ruff",
}


def main() -> None:
    print("=" * 65)
    print("FINLYSAI ENVIRONMENT VERIFICATION")
    print("=" * 65)
    print(f"Python: {platform.python_version()}")
    print(f"Platform: {platform.platform()}")
    failures = []

    for package, module in PACKAGES.items():
        try:
            importlib.import_module(module)
            version = importlib.metadata.version(package)
            print(f"[OK] {package:<32} {version}")
        except (ImportError, OSError, RuntimeError) as exc:
            failures.append(package)
            print(f"[FAILED] {package}: {exc}")

    for package in ("torch", "tensorflow"):
        if importlib.util.find_spec(package) is not None:
            failures.append(package)
            print(f"[FAILED] Forbidden dependency: {package}")
        else:
            print(f"[OK] {package} not installed")

    if failures:
        print(f"Verification failed: {', '.join(failures)}")
        sys.exit(1)

    import onnxruntime as ort

    providers = ort.get_available_providers()
    print(f"ONNX providers: {providers}")

    if "CPUExecutionProvider" not in providers:
        sys.exit("CPUExecutionProvider unavailable")

    print("=" * 65)
    print("Environment verification successful.")
    print("=" * 65)


if __name__ == "__main__":
    main()
