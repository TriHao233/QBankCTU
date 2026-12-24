"""EXP-02. Same PG effect and retry policy, solo workers, two repeats. Run only on scratch PG."""
import hashlib
import json
import os
import time
from pathlib import Path
from uuid import uuid4

import celery
from celery.contrib.testing.worker import start_worker
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from v3_platform.queue_service import claim_next_job, complete_job_fenced, enqueue_job, fail_job_fenced

engine = create_engine(os.environ["POSTGRES_DSN"])
assert engine.url.database == "qbankctu_v31_queue"
session = sessionmaker(engine, expire_on_commit=False)
app = celery.Celery("qqaf", broker="redis://QBankCTU-v31redis:6379/0")
app.conf.update(task_acks_late=True, task_reject_on_worker_lost=True, worker_prefetch_multiplier=1)
N = 24


def handler(db, run, n, attempt):
    if n % 8 == 0 and attempt == 1:
        raise TimeoutError("transient test fault")
    digest = hashlib.sha256(f"v31-{n}".encode()).hexdigest()
    db.execute(text("INSERT INTO exp02 VALUES (:run,:n,:d,clock_timestamp()) ON CONFLICT DO NOTHING"),
               dict(run=run, n=n, d=digest))
    return digest


@app.task(bind=True, max_retries=1, ignore_result=True)
def process(self, run, n):
    try:
        with session.begin() as db:
            handler(db, run, n, self.request.retries + 1)
    except TimeoutError as exc:
        raise self.retry(countdown=5, exc=exc)


def measure(mode, repeat):
    run = uuid4().hex
    with session.begin() as db:
        start = db.scalar(text("SELECT clock_timestamp()"))
    start_wall = time.perf_counter()
    for n in range(N):
        if mode == "pg":
            with session.begin() as db:
                enqueue_job(db, job_type="QUESTION_GENERATE", requested_by_user_id="u_fault_teacher",
                            subject_id="subj_fault", payload=dict(run=run, n=n), max_attempts=2)
        else:
            process.delay(run, n)
    while time.perf_counter() - start_wall < 28:
        if mode == "pg":
            with session.begin() as db:
                claimed = claim_next_job(db, worker_id="exp02")
            if claimed:
                job, token = claimed
                payload = job.payload_json
                assert payload["run"] == run
                args = dict(worker_id="exp02", fencing_token=token, job_id=job.id)
                with session.begin() as db:
                    try:
                        digest = handler(db, run, payload["n"], job.attempt_count)
                    except TimeoutError:
                        assert fail_job_fenced(db, error_message="transient test fault", **args) == "RETRYING"
                    else:
                        assert complete_job_fenced(db, result={"sha": digest}, **args)
                continue
        with session.begin() as db:
            rows = db.execute(text("SELECT n,d,ts FROM exp02 WHERE run=:run ORDER BY n"), {"run":run}).all()
        if len(rows) == N:
            break
        time.sleep(.05)
    return dict(mode=mode, repeat=repeat, expected=N, elapsed=time.perf_counter()-start_wall, faults=[0,8,16],
                effects=[dict(index=n, sha256=d, seconds=(ts-start).total_seconds()) for n,d,ts in rows])


if __name__ == "__main__":
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS exp02(run text,n int,d text,ts timestamptz,PRIMARY KEY(run,n))"))
    out = dict(celery=celery.__version__, results=[])
    with start_worker(app, concurrency=1, pool="solo", perform_ping_check=False, loglevel="ERROR"):
        for i in range(2):
            for name in (("pg","celery") if not i else ("celery","pg")):
                result = measure(name, i)
                print(name, i, len(result["effects"]), result["elapsed"], flush=True)
                out["results"].append(result)
                Path("/out/queue.json").write_text(json.dumps(out, indent=2), encoding="utf8")
