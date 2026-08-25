from vastai import Worker, WorkerConfig, HandlerConfig, LogActionConfig, BenchmarkConfig

# Sleep-task model configuration
MODEL_SERVER_URL           = 'http://127.0.0.1'
MODEL_SERVER_PORT          = 8080
MODEL_LOG_FILE             = '/var/log/portal/sleep-model.log'
MODEL_HEALTHCHECK_ENDPOINT = "/health"

MODEL_LOAD_LOG_MSG = [
    "Model Server Running",
]

MODEL_ERROR_LOG_MSGS = [
    "Traceback (most recent call last):"
]

# Benchmark: one short fixed-length sleep so recruited workers get a perf number
benchmark_dataset = [
    {"seconds": 1.0}
]

worker_config = WorkerConfig(
    model_server_url=MODEL_SERVER_URL,
    model_server_port=MODEL_SERVER_PORT,
    model_log_file=MODEL_LOG_FILE,
    model_healthcheck_url=MODEL_HEALTHCHECK_ENDPOINT,
    max_sessions=1,
    handlers=[
        # One task at a time per worker: queue-mode scaling with
        # requests_per_worker=1 pairs each task with a dedicated worker.
        HandlerConfig(
            route="/sleep",
            allow_parallel_requests=False,
            benchmark_config=BenchmarkConfig(
                dataset=benchmark_dataset, runs=1, do_warmup=False
            )
        ),
    ],
    log_action_config=LogActionConfig(
        on_load=MODEL_LOAD_LOG_MSG,
        on_error=MODEL_ERROR_LOG_MSGS
    )
)

Worker(worker_config).run()
