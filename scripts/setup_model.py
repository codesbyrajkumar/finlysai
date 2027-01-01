from pathlib import Path
from shutil import copy2

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from finlysai.config import MODEL_DIR, get_settings


def main() -> None:
    source = Path.home() / "projects/mindful/data/models/minilm"
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    if source.exists():
        for file in source.iterdir():
            if file.is_file():
                destination = MODEL_DIR / file.name

                if not destination.exists():
                    copy2(file, destination)

    models = sorted(MODEL_DIR.glob("*.onnx"))
    tokenizer_path = MODEL_DIR / "tokenizer.json"

    if not models or not tokenizer_path.exists():
        raise SystemExit("Compatible MiniLM model files not found")

    model_path = next(
        (path for path in models if path.name == "model.onnx"),
        models[0],
    )

    settings = get_settings()
    options = ort.SessionOptions()
    options.intra_op_num_threads = settings.onnx_threads
    options.inter_op_num_threads = 1

    session = ort.InferenceSession(
        str(model_path),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.enable_padding()

    encoded = tokenizer.encode_batch(
        [
            "Financial settlement reconciliation",
            "Suspicious transaction investigation",
            "Credit risk monitoring",
        ]
    )

    candidates = {
        "input_ids": np.asarray(
            [item.ids for item in encoded],
            dtype=np.int64,
        ),
        "attention_mask": np.asarray(
            [item.attention_mask for item in encoded],
            dtype=np.int64,
        ),
        "token_type_ids": np.asarray(
            [item.type_ids for item in encoded],
            dtype=np.int64,
        ),
    }

    inputs = {item.name: candidates[item.name] for item in session.get_inputs()}

    hidden = session.run(None, inputs)[0]
    mask = candidates["attention_mask"][..., None]

    if hidden.ndim == 3:
        embeddings = (hidden * mask).sum(axis=1)
        embeddings /= np.maximum(mask.sum(axis=1), 1)
    elif hidden.ndim == 2:
        embeddings = hidden
    else:
        raise ValueError("Unexpected model output shape")

    embeddings = embeddings.astype(np.float32)
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings /= np.maximum(norms, 1e-12)

    assert embeddings.shape == (3, 384)
    assert np.allclose(
        np.linalg.norm(embeddings, axis=1),
        1.0,
        atol=1e-5,
    )

    print(f"Model: {model_path.name}")
    print(f"Providers: {session.get_providers()}")
    print(f"Embedding shape: {embeddings.shape}")
    print(f"Embedding dtype: {embeddings.dtype}")
    print("MiniLM ONNX verification successful")


if __name__ == "__main__":
    main()
