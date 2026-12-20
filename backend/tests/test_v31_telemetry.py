"""Real SDK export with a synthetic parent and no private content in the sink."""
import json

import structlog
from opentelemetry import propagate

from v3_platform.telemetry import ai_tracer, mark, provider


def test_trace_link_duration_status_and_allowlist():
    records = []
    parent = provider.get_tracer("qbankctu.api")
    child = provider.get_tracer("qbankctu.worker")
    carrier = {}
    with structlog.testing.capture_logs() as records:
        with parent.start_as_current_span("POST") as request:
            request.set_attribute("request.id", "req")
            request.set_attribute("http.route", "/api/v3/jobs/{id}")
            request.set_attribute("authorization", "PRIVATE_TOKEN")
            propagate.inject(carrier)
            mark("HTTP_202")
        with child.start_as_current_span("QUESTION_EVALUATE", context=propagate.extract(carrier)) as job:
            job.set_attribute("job.id", "job")
            job.add_event("PRIVATE_DOCUMENT")
            with ai_tracer.start_as_current_span("evaluate") as inference:
                inference.set_attribute("answer_key", "PRIVATE_ANSWER")
                inference.set_attribute("version.id", "version")
                inference.set_attribute("evaluation.id", "evaluation")
                mark("EVALUATION_ERROR", error=True)
            mark("COMPLETED")
    assert len(records) == 3 and "PRIVATE" not in json.dumps(records)
    assert len({r["trace_id"] for r in records}) == 1
    first, model, worker = records
    assert worker["parent_id"] == first["span_id"]
    assert model["parent_id"] == worker["span_id"]
    assert model["status"] == "ERROR" and worker["status"] == "OK"
    assert model["fields"]["evaluation.id"] == "evaluation"
    assert all(r["duration_ms"] >= 0 for r in records)
