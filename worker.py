import uuid
from pathlib import Path

from vastai import Worker, WorkerConfig, HandlerConfig, LogActionConfig, BenchmarkConfig

FATAL_TOKEN = uuid.uuid4().hex
Path("/tmp/as2840_fatal_token").write_text(FATAL_TOKEN)

# Sleep-task model configuration
MODEL_SERVER_URL           = 'http://127.0.0.1'
MODEL_SERVER_PORT          = 8080
MODEL_LOG_FILE             = '/var/log/portal/sleep-model.log'
MODEL_HEALTHCHECK_ENDPOINT = "/health"

MODEL_LOAD_LOG_MSG = [
    "Model Server Running",
]

MODEL_ERROR_LOG_MSGS = [
    f"AS2840_FATAL_MODEL_ERROR {FATAL_TOKEN}"
]

# Benchmark: one short fixed-length sleep so recruited workers get a perf number
benchmark_dataset = [
    {"tokens": 256}
]

worker_config = WorkerConfig(
    model_server_url=MODEL_SERVER_URL,
    model_server_port=MODEL_SERVER_PORT,
    model_log_file=MODEL_LOG_FILE,
    model_healthcheck_url=MODEL_HEALTHCHECK_ENDPOINT,
    max_sessions=1,
    handlers=[
        # Parallel sleeps: the autoscaler's requests_per_worker caps how many
        # tasks land on a worker; the handler must accept them concurrently.
        HandlerConfig(
            route="/sleep",
            allow_parallel_requests=True,
            max_queue_time=600.0,
            workload_calculator=lambda data: data.get("tokens", 256),
            benchmark_config=BenchmarkConfig(
                dataset=benchmark_dataset, concurrency=10, runs=3
            )
        ),
    ],
    log_action_config=LogActionConfig(
        on_load=MODEL_LOAD_LOG_MSG,
        on_error=MODEL_ERROR_LOG_MSGS
    )
)

Worker(worker_config).run()
