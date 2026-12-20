"""Fetch the two CPU challengers into a disposable directory, validating the upstream file hashes."""
import hashlib
import json
import sys
from pathlib import Path
from urllib.request import urlopen


def fetch(directory, repo, revision, files):
    url = "https://huggingface.co/" + repo
    info = json.load(urlopen(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true", timeout=30))
    assert info["sha"] == revision and info["cardData"]["license"] == "mit"
    directory.mkdir(parents=True, exist_ok=True)
    for name in files:
        target = directory / name
        metadata = next(x for x in info["siblings"] if x["rfilename"] == name)
        size = metadata["size"]
        if not target.is_file() or target.stat().st_size != size:
            with urlopen(f"{url}/resolve/{revision}/{name}?download=true", timeout=90) as response:
                with target.open("wb") as out:
                    while data := response.read(1 << 20):
                        out.write(data)
        assert target.stat().st_size == size
        with target.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if "lfs" in metadata:
            assert digest == metadata["lfs"]["sha256"]
        else:
            assert hashlib.sha1(f"blob {size}\0".encode() + target.read_bytes()).hexdigest() == metadata["blobId"]
        print(repo, revision, name, size, digest, flush=True)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    fetch(folder, "BAAI/bge-m3", "5617a9f61b028005a4858fdac845db406aefb181", ["sparse_linear.pt"])
    fetch(folder / "e5", "intfloat/multilingual-e5-small", "614241f622f53c4eeff9890bdc4f31cfecc418b3",
          ["config.json", "tokenizer_config.json", "tokenizer.json", "special_tokens_map.json", "model.safetensors"])
