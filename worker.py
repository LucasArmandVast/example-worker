import os
import random

import nltk

from vastai import Worker, WorkerConfig, HandlerConfig, LogActionConfig, BenchmarkConfig

MODEL_SERVER_URL           = 'http://127.0.0.1'
MODEL_SERVER_PORT          = 18000
MODEL_LOG_FILE             = '/var/log/portal/vllm.log'
MODEL_HEALTHCHECK_ENDPOINT = "/health"

MODEL_LOAD_LOG_MSG = [
    "Application startup complete.",
]

MODEL_ERROR_LOG_MSGS = [
    "INFO exited: vllm",
    "RuntimeError: Engine",
    "Traceback (most recent call last):"
]

MODEL_INFO_LOG_MSGS = [
    '"message":"Download'
]

BENCHMARK_MAX_TOKENS = 500

nltk.download("words")
WORD_LIST = nltk.corpus.words.words()


def exact_max_tokens(payload: dict) -> dict:
    payload = dict(payload)
    payload["ignore_eos"] = True
    payload["min_tokens"] = payload.get("max_tokens", 0)
    return payload


def completions_benchmark_generator() -> dict:
    model = os.environ.get("MODEL_NAME")
    if not model:
        raise ValueError("MODEL_NAME environment variable not set")
    prompt = " ".join(random.choices(WORD_LIST, k=250))
    return exact_max_tokens({
        "model": model,
        "prompt": prompt,
        "temperature": 0.7,
        "max_tokens": BENCHMARK_MAX_TOKENS,
    })


def max_tokens_workload(data: dict) -> float:
    return data.get("max_tokens", 0)


worker_config = WorkerConfig(
    model_server_url=MODEL_SERVER_URL,
    model_server_port=MODEL_SERVER_PORT,
    model_log_file=MODEL_LOG_FILE,
    model_healthcheck_url=MODEL_HEALTHCHECK_ENDPOINT,
    handlers=[
        HandlerConfig(
            route="/v1/completions",
            workload_calculator=max_tokens_workload,
            request_parser=exact_max_tokens,
            allow_parallel_requests=True,
            max_queue_time=600.0,
            benchmark_config=BenchmarkConfig(
                generator=completions_benchmark_generator,
                concurrency=10,
                runs=3,
            )
        ),
        HandlerConfig(
            route="/v1/chat/completions",
            workload_calculator=max_tokens_workload,
            request_parser=exact_max_tokens,
            allow_parallel_requests=True,
            max_queue_time=600.0,
        )
    ],
    log_action_config=LogActionConfig(
        on_load=MODEL_LOAD_LOG_MSG,
        on_error=MODEL_ERROR_LOG_MSGS,
        on_info=MODEL_INFO_LOG_MSGS
    )
)

Worker(worker_config).run()
