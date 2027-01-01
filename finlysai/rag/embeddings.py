from functools import lru_cache

import numpy as np
import onnxruntime as ort
from langchain_core.embeddings import Embeddings
from tokenizers import Tokenizer

from finlysai.config import MODEL_DIR, get_settings


class MiniLMEmbeddings(Embeddings):
    def __init__(self):
        settings = get_settings()

        models = sorted(MODEL_DIR.glob("*.onnx"))

        if not models:
            raise FileNotFoundError("MiniLM ONNX model unavailable")

        model_path = next(
            (path for path in models if path.name == "model.onnx"),
            models[0],
        )

        self.tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))

        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()

        options = ort.SessionOptions()
        options.intra_op_num_threads = settings.onnx_threads
        options.inter_op_num_threads = 1

        self.session = ort.InferenceSession(
            str(model_path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )

        self.batch_size = settings.embedding_batch_size

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        encoded = self.tokenizer.encode_batch(texts)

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

        inputs = {
            item.name: candidates[item.name] for item in self.session.get_inputs()
        }

        output = self.session.run(None, inputs)[0]

        if output.ndim == 3:
            mask = candidates["attention_mask"][..., None]

            output = (output * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)

        if output.ndim != 2 or output.shape[1] != 384:
            raise ValueError("Invalid MiniLM embedding shape")

        output = output.astype(np.float32)

        norms = np.linalg.norm(output, axis=1, keepdims=True)

        output /= np.maximum(norms, 1e-12)

        return output.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings = []

        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]

            embeddings.extend(self._embed_batch(batch))

        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self._embed_batch([text])[0]


@lru_cache
def get_embeddings() -> MiniLMEmbeddings:
    return MiniLMEmbeddings()
