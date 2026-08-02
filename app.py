import json
import os
from typing import Any

import requests
from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

PROMETHEUS_URL = os.getenv(
    "PROMETHEUS_URL",
    "http://localhost:9090",
).rstrip("/")

AI_BASE_URL = os.getenv(
    "OPENAI_BASE_URL",
    "https://kendr.org/v1",
).rstrip("/")

AI_API_KEY = (
    os.getenv("KENDR_API_KEY")
    or os.getenv("OPENAI_API_KEY")
)

OPENAI_MODEL = os.getenv(
    "OPENAI_MODEL",
    "kendr-intelligent",
)

PROMETHEUS_TIMEOUT_SECONDS = 10


def get_ai_client() -> OpenAI:
    if not AI_API_KEY:
        raise RuntimeError(
            "Set KENDR_API_KEY or OPENAI_API_KEY before running AI analysis."
        )

    return OpenAI(
        base_url=AI_BASE_URL,
        api_key=AI_API_KEY,
    )

# PromQL queries that the agent will examine.
PROMETHEUS_QUERIES = {
    "target_up_by_job_instance": "up",

    "targets_down": "sum(up == 0) or vector(0)",

    "scrape_duration_seconds_by_target": "scrape_duration_seconds",

    "scrape_samples_scraped_by_target": "scrape_samples_scraped",

    "app_total_requests_by_endpoint_status": (
        "sum by (endpoint, method, status) "
        "(demo_http_requests_total)"
    ),

    "app_request_rate_by_endpoint_status": (
        "sum by (endpoint, method, status) "
        "(rate(demo_http_requests_total[5m]))"
    ),

    "app_5xx_error_rate": (
        'sum(rate(demo_http_requests_total{status=~"5.."}[5m])) '
        "or vector(0)"
    ),

    "app_5xx_error_percentage": (
        "100 * ("
        'sum(rate(demo_http_requests_total{status=~"5.."}[5m])) '
        "/ clamp_min(sum(rate(demo_http_requests_total[5m])), 0.001)"
        ") or vector(0)"
    ),

    "app_latency_p50_seconds_by_endpoint": (
        "histogram_quantile(0.50, "
        "sum by (endpoint, le) "
        "(rate(demo_request_duration_seconds_bucket[5m])))"
    ),

    "app_latency_p95_seconds_by_endpoint": (
        "histogram_quantile(0.95, "
        "sum by (endpoint, le) "
        "(rate(demo_request_duration_seconds_bucket[5m])))"
    ),

    "app_latency_avg_seconds_by_endpoint": (
        "sum by (endpoint) "
        "(rate(demo_request_duration_seconds_sum[5m])) "
        "/ clamp_min("
        "sum by (endpoint) "
        "(rate(demo_request_duration_seconds_count[5m])), "
        "0.001)"
    ),

    "app_active_users": "demo_active_users",

    "app_process_cpu_seconds_rate": (
        'rate(process_cpu_seconds_total{job="flask-application"}[5m])'
    ),

    "app_process_memory_resident_mb": (
        'process_resident_memory_bytes{job="flask-application"} '
        "/ 1024 / 1024"
    ),

    "app_open_file_descriptors": (
        'process_open_fds{job="flask-application"}'
    ),

    "app_uptime_seconds": (
        'time() - process_start_time_seconds{job="flask-application"}'
    ),

    "prometheus_tsdb_head_series": "prometheus_tsdb_head_series",

    "prometheus_config_reload_success": (
        "prometheus_config_last_reload_successful"
    ),
}


def query_prometheus(promql: str) -> dict[str, Any]:
    """
    Execute an instant PromQL query against Prometheus.
    """

    endpoint = f"{PROMETHEUS_URL}/api/v1/query"

    try:
        response = requests.get(
            endpoint,
            params={"query": promql},
            timeout=PROMETHEUS_TIMEOUT_SECONDS,
        )

        response.raise_for_status()
        payload = response.json()

        if payload.get("status") != "success":
            return {
                "status": "error",
                "message": payload.get(
                    "error",
                    "Prometheus returned an unsuccessful response",
                ),
            }

        results = payload.get("data", {}).get("result", [])

        return {
            "status": "success",
            "result_type": payload.get(
                "data",
                {},
            ).get("resultType"),
            "results": results,
        }

    except requests.ConnectionError:
        return {
            "status": "error",
            "message": (
                f"Could not connect to Prometheus at "
                f"{PROMETHEUS_URL}"
            ),
        }

    except requests.Timeout:
        return {
            "status": "error",
            "message": "Prometheus request timed out",
        }

    except requests.RequestException as error:
        return {
            "status": "error",
            "message": str(error),
        }

    except ValueError:
        return {
            "status": "error",
            "message": "Prometheus returned invalid JSON",
        }


def collect_metrics() -> dict[str, Any]:
    """
    Run every configured PromQL query.
    """

    collected_metrics = {}

    for metric_name, promql in PROMETHEUS_QUERIES.items():
        print(f"Running: {metric_name}")

        collected_metrics[metric_name] = {
            "promql": promql,
            "response": query_prometheus(promql),
        }

    return collected_metrics


def analyse_with_ai(
    metrics: dict[str, Any],
) -> str:
    """
    Ask the LLm model to interpret the Prometheus results.
    """

    instructions = """
You are a simple Site Reliability Engineering monitoring agent.

Analyse the supplied Prometheus metric results.

Your response must contain:

1. Overall status: HEALTHY, WARNING, CRITICAL, or UNKNOWN
2. A short summary
3. Important observations
4. Possible problems
5. Recommended actions

Rules:

- Do not invent metric values.
- Clearly mention unavailable metrics.
- A target with up=0 should be treated as unavailable.
- Use endpoint, status, latency, process, and scrape metrics when available.
- Distinguish no recent traffic from a missing metric.
- Highlight 5xx responses, high p95 latency, high memory usage, high CPU usage, and failed scrapes.
- Prefer recommended actions tied to specific endpoints, targets, or metric names.
- Keep the response concise and understandable.
"""

    metric_data = json.dumps(
        metrics,
        indent=2,
    )

    response = get_ai_client().chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {
                "role": "system",
                "content": instructions,
            },
            {
                "role": "user",
                "content": (
                    "Analyse these Prometheus results:\n\n"
                    f"{metric_data}"
                ),
            },
        ],
    )

    return response.choices[0].message.content or ""


def main() -> None:
    print("=" * 60)
    print("Prometheus AI Monitoring Agent")
    print("=" * 60)

    metrics = collect_metrics()

    print("\nCollected Prometheus data:")
    print(json.dumps(metrics, indent=2))

    print("\nSending metric data to the AI agent...\n")

    try:
        report = analyse_with_ai(metrics)

        print("=" * 60)
        print("AI OBSERVABILITY REPORT")
        print("=" * 60)
        print(report)

    except Exception as error:
        print("OpenAI analysis failed.")
        print(f"Reason: {error}")


if __name__ == "__main__":
    main()
