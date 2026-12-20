"""Sequential Stage-Based GPU Scheduler for 6GB VRAM Demo Profile (Section 6.2 / ADR-006).

On single-GPU 6GB VRAM hosts (verified RTX 3060 Laptop 6,144 MiB), loading Generator Model A
and Evaluator Model B simultaneously causes VRAM exhaustion / CPU thrashing.
This scheduler executes batches strictly in sequential stages:
    1. Stage A (Generation Batch): load Model A -> run all generation items -> explicit unload (`keep_alive=0`).
    2. Stage B (Evaluation Batch): load Model B -> run all Blind Solver & Pedagogical checks -> explicit unload (`keep_alive=0`).
    3. Embeddings (`BAAI/bge-m3`) and Reranker (`BAAI/bge-reranker-v2-m3`) remain pinned on CPU.
"""
from __future__ import annotations

from time import perf_counter
from typing import Any, Callable, Protocol

from pydantic import BaseModel, Field


class ModelRuntimeController(Protocol):
    def load_model(self, model_name: str, *, num_ctx: int = 4096) -> None: ...

    def unload_model(self, model_name: str) -> None: ...


class StageExecutionLog(BaseModel):
    stage: str  # "GENERATION_STAGE_A" | "EVALUATION_STAGE_B"
    model_name: str
    items_processed: int
    duration_ms: float
    unloaded_cleanly: bool = True


class SequentialBatchResult(BaseModel):
    generated_count: int
    evaluated_count: int
    model_swaps: int
    stage_logs: list[StageExecutionLog] = Field(default_factory=list)


class OllamaModelRuntimeController:
    """Real Ollama HTTP runtime controller issuing `keep_alive: 0` to release 6GB VRAM cleanly."""

    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def load_model(self, model_name: str, *, num_ctx: int = 4096) -> None:
        import httpx

        httpx.post(
            f"{self.base_url}/api/generate",
            json={
                "model": model_name,
                "prompt": "",
                "keep_alive": "5m",
                "options": {"num_ctx": num_ctx},
            },
            timeout=self.timeout_seconds,
        ).raise_for_status()

    def unload_model(self, model_name: str) -> None:
        import httpx

        httpx.post(
            f"{self.base_url}/api/generate",
            json={"model": model_name, "prompt": "", "keep_alive": 0},
            timeout=self.timeout_seconds,
        ).raise_for_status()


class SequentialStageGPUScheduler:
    """Guarantees mutual exclusion between Model A and Model B on 6GB VRAM hosts."""

    def __init__(
        self,
        *,
        runtime: ModelRuntimeController,
        generator_model: str = "qwen3.5:4b",
        evaluator_model: str = "gemma3:4b",
        num_ctx: int = 4096,
    ) -> None:
        self.runtime = runtime
        self.generator_model = generator_model
        self.evaluator_model = evaluator_model
        self.num_ctx = num_ctx
        self.active_loaded_model: str | None = None

    def run_staged_batch(
        self,
        generation_tasks: list[Callable[[], Any]],
        evaluation_factory: Callable[[list[Any]], list[Callable[[], Any]]],
    ) -> tuple[list[Any], list[Any], SequentialBatchResult]:
        logs: list[StageExecutionLog] = []
        swaps = 0

        # Stage A: Batch Generation on Model A
        t0 = perf_counter()
        self.runtime.load_model(self.generator_model, num_ctx=self.num_ctx)
        self.active_loaded_model = self.generator_model
        gen_outputs: list[Any] = []
        try:
            for task in generation_tasks:
                gen_outputs.append(task())
        finally:
            self.runtime.unload_model(self.generator_model)
            self.active_loaded_model = None
            swaps += 1
        logs.append(
            StageExecutionLog(
                stage="GENERATION_STAGE_A",
                model_name=self.generator_model,
                items_processed=len(gen_outputs),
                duration_ms=round((perf_counter() - t0) * 1000.0, 2),
                unloaded_cleanly=True,
            )
        )

        # Stage B: Batch Evaluation on Model B (strictly AFTER Model A is unloaded!)
        eval_tasks = evaluation_factory(gen_outputs)
        t1 = perf_counter()
        self.runtime.load_model(self.evaluator_model, num_ctx=self.num_ctx)
        self.active_loaded_model = self.evaluator_model
        eval_outputs: list[Any] = []
        try:
            for task in eval_tasks:
                eval_outputs.append(task())
        finally:
            self.runtime.unload_model(self.evaluator_model)
            self.active_loaded_model = None
            swaps += 1
        logs.append(
            StageExecutionLog(
                stage="EVALUATION_STAGE_B",
                model_name=self.evaluator_model,
                items_processed=len(eval_outputs),
                duration_ms=round((perf_counter() - t1) * 1000.0, 2),
                unloaded_cleanly=True,
            )
        )

        return (
            gen_outputs,
            eval_outputs,
            SequentialBatchResult(
                generated_count=len(gen_outputs),
                evaluated_count=len(eval_outputs),
                model_swaps=swaps,
                stage_logs=logs,
            ),
        )
