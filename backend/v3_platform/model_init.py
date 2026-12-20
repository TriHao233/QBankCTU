"""Verify the selected GGUF manifests before starting the V3 worker."""
import os

import httpx

SELECTED = {
    "qwen3.5:4b": ("qwen35", "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"),
    "gemma3:4b": ("gemma3", "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7"),
}


def verify_manifest(name: str, entry: dict) -> None:
    family, digest = SELECTED[name]
    details = entry.get("details", {})
    if (entry.get("digest") != digest or details.get("family") != family
            or details.get("format") != "gguf" or details.get("quantization_level") != "Q4_K_M"):
        raise RuntimeError(f"Unexpected model manifest for {name}")


def main() -> None:
    with httpx.Client(base_url=os.environ["OLLAMA_HOST"], timeout=1800) as client:
        for name in SELECTED:
            models = {m["name"]: m for m in client.get("/api/tags").raise_for_status().json()["models"]}
            if name not in models:
                client.post("/api/pull", json={"model": name, "stream": False}).raise_for_status()
                models = {m["name"]: m for m in client.get("/api/tags").raise_for_status().json()["models"]}
            verify_manifest(name, models[name])
            print(name, models[name]["digest"], "Q4_K_M")


if __name__ == "__main__":
    main()
