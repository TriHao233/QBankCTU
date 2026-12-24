"""Local SDK export through rotated container logs. Never serialize payloads, URLs or span events."""
from __future__ import annotations

import logging
from collections.abc import Sequence

import structlog
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import StatusCode, get_current_span

ALLOWED = frozenset({
    "request.id", "http.response.status_code", "http.route", "job.id", "job.attempt", "worker.id",
    "version.id", "evaluation.id", "model.name", "result", "slot",
})


def configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )


class LocalExporter(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        logger = structlog.get_logger("qbankctu.trace")
        for span in spans:
            if span.context is None or span.start_time is None or span.end_time is None:
                continue
            logger.info(
                "otel_span", operation=span.name, service=span.instrumentation_scope.name,
                trace_id=format(span.context.trace_id, "032x"), span_id=format(span.context.span_id, "016x"),
                parent_id=format(span.parent.span_id, "016x") if span.parent else None,
                duration_ms=round((span.end_time - span.start_time) / 1e6, 3), status=span.status.status_code.name,
                fields={k: v for k, v in (span.attributes or {}).items() if k in ALLOWED},
            )
        return SpanExportResult.SUCCESS


provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(LocalExporter()))
ai_tracer = provider.get_tracer("qbankctu.ai")


def mark(outcome: str, *, error: bool = False) -> None:
    span = get_current_span()
    span.set_attribute("result", outcome)
    span.set_status(StatusCode.ERROR if error else StatusCode.OK)
