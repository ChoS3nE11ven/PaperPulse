"""MiniLM-L6-v2 ONNX on CPU with the model's 256-token truncation and mean pooling."""
from langchain_core.embeddings import Embeddings
from tokenizers import Tokenizer
import numpy as np
import onnxruntime as ort


class LocalMiniLM(Embeddings):
    def __init__(self, model):
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(model / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.tok = Tokenizer.from_file(str(model / "tokenizer.json"))
        self.tok.enable_truncation(max_length=256)
        self.tok.enable_padding(pad_id=0, pad_token="[PAD]")
        self.names = {inp.name for inp in self.session.get_inputs()}
        self.memo = {}

    def embed_documents(self, texts):
        docs = list(dict.fromkeys(t for t in texts if t not in self.memo))
        for i in range(0, len(docs), 16):
            section = docs[i : i + 16]
            tokens = self.tok.encode_batch([x.replace("\n", " ") for x in section])
            values = {
                key: np.array([getattr(t, attr) for t in tokens], dtype=np.int64)
                for key, attr in [
                    ("input_ids", "ids"),
                    ("attention_mask", "attention_mask"),
                    ("token_type_ids", "type_ids"),
                ]
                if key in self.names
            }
            result = self.session.run(None, values)[0]
            mask = values["attention_mask"][..., None].astype("float32")
            mean = (result * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)
            out = mean / np.maximum(np.linalg.norm(mean, axis=1, keepdims=True), 1e-12)
            if out.shape != (len(section), 384) or not np.all(np.isfinite(out)):
                raise ValueError("Invalid embedding dimensions or values")
            self.memo.update(zip(section, out.tolist()))
        return [self.memo[t] for t in texts]

    def embed_query(self, text):
        return self.embed_documents([text])[0]
