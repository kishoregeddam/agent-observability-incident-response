"""Utility script to generate normal traffic or trigger sample production alerts."""

import argparse
import httpx

BASE_URL = "http://localhost:8000"


def main():
    parser = argparse.ArgumentParser(description="Generate traffic or trigger sample alerts.")
    parser.add_argument(
        "--mode",
        choices=["normal", "error-spike", "latency-spike", "cost-spike"],
        default="normal",
        help="Traffic pattern to send to the agent",
    )
    parser.add_argument("--count", type=int, default=15, help="Number of requests to send")
    args = parser.parse_args()

    print(f"Sending {args.count} requests in '{args.mode}' mode to {BASE_URL}/invoke ...")
    with httpx.Client(timeout=15.0) as client:
        for i in range(args.count):
            payload = {"query": "How do I request a refund for my order?"}
            if args.mode == "error-spike":
                payload["simulate_error"] = True
            elif args.mode == "latency-spike":
                payload["simulate_latency_sec"] = 3.5
            elif args.mode == "cost-spike":
                payload["simulate_high_cost"] = True

            try:
                resp = client.post(f"{BASE_URL}/invoke", json=payload)
                print(f"[{i+1}/{args.count}] HTTP {resp.status_code}")
            except Exception as exc:
                print(f"[{i+1}/{args.count}] Request failed: {exc}")

    print("Done. Check Prometheus Alerts (http://localhost:9090/alerts) and Jaeger (http://localhost:16686).")


if __name__ == "__main__":
    main()
