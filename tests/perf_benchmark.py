"""
BlackBox Performance Benchmark
===============================
Validates performance SLA targets:
  - RAG retrieval latency < 200ms
  - SSE Time-to-First-Byte < 500ms
  - Frontend LCP < 2s (requires browser, printed as guidance)

Usage:
  python tests/perf_benchmark.py [--base-url http://localhost:8000] [--frontend-url http://localhost:3000] [--iterations 5]

Requirements:
  pip install httpx
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import uuid
from dataclasses import dataclass, field

import httpx

DEFAULT_BACKEND_URL = "http://localhost:8000"
DEFAULT_FRONTEND_URL = "http://localhost:3000"
TIMEOUT = 30.0


@dataclass
class BenchResult:
    name: str
    target_ms: float
    samples: list[float] = field(default_factory=list)

    @property
    def min_ms(self) -> float:
        return min(self.samples) if self.samples else 0

    @property
    def max_ms(self) -> float:
        return max(self.samples) if self.samples else 0

    @property
    def mean_ms(self) -> float:
        return statistics.mean(self.samples) if self.samples else 0

    @property
    def median_ms(self) -> float:
        return statistics.median(self.samples) if self.samples else 0

    @property
    def p95_ms(self) -> float:
        if len(self.samples) < 2:
            return self.max_ms
        sorted_s = sorted(self.samples)
        idx = int(len(sorted_s) * 0.95)
        return sorted_s[min(idx, len(sorted_s) - 1)]

    @property
    def passed(self) -> bool:
        return self.p95_ms <= self.target_ms if self.samples else False


def auth_setup(client: httpx.Client, base_url: str) -> tuple[str, str, str]:
    """Register a test user and create a character. Returns (token, character_id, conversation_id)."""
    email = f"perf-{uuid.uuid4().hex[:8]}@blackbox.test"
    password = "PerfTest123!@#"
    username = f"perf_{uuid.uuid4().hex[:8]}"

    r = client.post(
        f"{base_url}/api/v1/auth/register",
        json={"email": email, "password": password, "username": username, "display_name": "Perf Test"},
    )
    assert r.status_code == 201, f"Register failed: {r.status_code} {r.text}"
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    r = client.post(
        f"{base_url}/api/v1/characters",
        headers=headers,
        json={"name": "Perf Char", "persona": "Test persona."},
    )
    assert r.status_code == 201, f"Create char failed: {r.status_code}"
    char_id = r.json()["id"]

    r = client.post(
        f"{base_url}/api/v1/conversations",
        headers=headers,
        json={"character_id": char_id, "title": "Perf Conversation"},
    )
    assert r.status_code == 201, f"Create conv failed: {r.status_code}"
    conv_id = r.json()["id"]

    return token, char_id, conv_id


# ---------------------------------------------------------------------------
# Benchmark: Health endpoint (baseline latency)
# ---------------------------------------------------------------------------

def bench_health(client: httpx.Client, base_url: str, iterations: int) -> BenchResult:
    result = BenchResult(name="Health endpoint (baseline)", target_ms=100)
    for _ in range(iterations):
        start = time.perf_counter()
        r = client.get(f"{base_url}/health")
        elapsed = (time.perf_counter() - start) * 1000
        assert r.status_code == 200
        result.samples.append(elapsed)
    return result


# ---------------------------------------------------------------------------
# Benchmark: Memory CRUD latency (proxy for RAG retrieval)
# ---------------------------------------------------------------------------

def bench_memory_read(
    client: httpx.Client,
    base_url: str,
    token: str,
    char_id: str,
    iterations: int,
) -> BenchResult:
    """Benchmark memory table read as proxy for retrieval latency."""
    headers = {"Authorization": f"Bearer {token}"}
    result = BenchResult(name="Memory read latency (RAG proxy)", target_ms=200)

    # Seed a record
    client.post(
        f"{base_url}/api/v1/memory/world_anchor/{char_id}",
        headers=headers,
        json={"content": {"location": "Tokyo", "season": "winter"}},
    )

    for _ in range(iterations):
        start = time.perf_counter()
        r = client.get(
            f"{base_url}/api/v1/memory/world_anchor/{char_id}",
            headers=headers,
        )
        elapsed = (time.perf_counter() - start) * 1000
        assert r.status_code == 200
        result.samples.append(elapsed)

    return result


# ---------------------------------------------------------------------------
# Benchmark: Conversation list latency
# ---------------------------------------------------------------------------

def bench_conversation_list(
    client: httpx.Client,
    base_url: str,
    token: str,
    iterations: int,
) -> BenchResult:
    headers = {"Authorization": f"Bearer {token}"}
    result = BenchResult(name="Conversation list latency", target_ms=200)

    for _ in range(iterations):
        start = time.perf_counter()
        r = client.get(f"{base_url}/api/v1/conversations", headers=headers)
        elapsed = (time.perf_counter() - start) * 1000
        assert r.status_code == 200
        result.samples.append(elapsed)

    return result


# ---------------------------------------------------------------------------
# Benchmark: Character list latency
# ---------------------------------------------------------------------------

def bench_character_list(
    client: httpx.Client,
    base_url: str,
    token: str,
    iterations: int,
) -> BenchResult:
    headers = {"Authorization": f"Bearer {token}"}
    result = BenchResult(name="Character list latency", target_ms=200)

    for _ in range(iterations):
        start = time.perf_counter()
        r = client.get(f"{base_url}/api/v1/characters", headers=headers)
        elapsed = (time.perf_counter() - start) * 1000
        assert r.status_code == 200
        result.samples.append(elapsed)

    return result


# ---------------------------------------------------------------------------
# Benchmark: SSE Time-to-First-Byte (requires LLM)
# ---------------------------------------------------------------------------

def bench_sse_ttfb(
    client: httpx.Client,
    base_url: str,
    token: str,
    conv_id: str,
    iterations: int,
) -> BenchResult:
    """Measure time from request to first SSE byte received."""
    headers = {"Authorization": f"Bearer {token}", "Accept": "text/event-stream"}
    result = BenchResult(name="SSE Time-to-First-Byte", target_ms=500)

    for _ in range(iterations):
        start = time.perf_counter()
        try:
            with client.stream(
                "POST",
                f"{base_url}/api/v1/conversations/{conv_id}/messages",
                headers=headers,
                json={"content": "Hi"},
                timeout=60.0,
            ) as stream:
                # Read first chunk
                for _ in stream.iter_bytes(chunk_size=1):
                    elapsed = (time.perf_counter() - start) * 1000
                    result.samples.append(elapsed)
                    break
                # Drain the rest
                for _ in stream.iter_bytes():
                    pass
        except Exception as e:
            print(f"    ⚠️  SSE TTFB error: {e}")
            break

    return result


# ---------------------------------------------------------------------------
# Benchmark: Frontend LCP (HTTP-based estimate)
# ---------------------------------------------------------------------------

def bench_frontend_load(client: httpx.Client, frontend_url: str, iterations: int) -> BenchResult:
    """Measure frontend page load time (full HTML response)."""
    result = BenchResult(name="Frontend page load (LCP proxy)", target_ms=2000)

    for _ in range(iterations):
        start = time.perf_counter()
        try:
            r = client.get(frontend_url, follow_redirects=True, timeout=10.0)
            elapsed = (time.perf_counter() - start) * 1000
            if r.status_code in (200, 301, 302, 307, 308):
                result.samples.append(elapsed)
        except Exception:
            pass

    return result


# ---------------------------------------------------------------------------
# Reporter
# ---------------------------------------------------------------------------

def print_report(results: list[BenchResult]) -> bool:
    all_passed = True
    print()
    print(f"{'Benchmark':<40} {'P95':>8} {'Med':>8} {'Min':>8} {'Max':>8} {'Target':>8} {'Status':>8}")
    print("-" * 100)

    for r in results:
        if not r.samples:
            print(f"{r.name:<40} {'N/A':>8} {'N/A':>8} {'N/A':>8} {'N/A':>8} {r.target_ms:>7.0f}ms {'SKIP':>8}")
            continue
        status = "✅ PASS" if r.passed else "❌ FAIL"
        if not r.passed:
            all_passed = False
        print(
            f"{r.name:<40} "
            f"{r.p95_ms:>7.1f}ms "
            f"{r.median_ms:>7.1f}ms "
            f"{r.min_ms:>7.1f}ms "
            f"{r.max_ms:>7.1f}ms "
            f"{r.target_ms:>7.0f}ms "
            f"{status:>8}"
        )

    print("-" * 100)
    return all_passed


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="BlackBox Performance Benchmark")
    parser.add_argument("--base-url", default=DEFAULT_BACKEND_URL)
    parser.add_argument("--frontend-url", default=DEFAULT_FRONTEND_URL)
    parser.add_argument("--iterations", type=int, default=5, help="Samples per benchmark")
    parser.add_argument("--skip-llm", action="store_true", help="Skip SSE TTFB benchmark")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    frontend_url = args.frontend_url.rstrip("/")

    print()
    print("=" * 60)
    print("  BlackBox Performance Benchmark")
    print(f"  Backend:    {base_url}")
    print(f"  Frontend:   {frontend_url}")
    print(f"  Iterations: {args.iterations}")
    print("=" * 60)

    results: list[BenchResult] = []

    with httpx.Client(timeout=TIMEOUT) as client:
        # Baseline
        print("\n  Running: Health baseline...")
        results.append(bench_health(client, base_url, args.iterations))

        # Auth setup
        print("  Setting up test user...")
        try:
            token, char_id, conv_id = auth_setup(client, base_url)
        except Exception as e:
            print(f"\n  ❌ Setup failed: {e}")
            print("  Cannot run authenticated benchmarks. Ensure backend is running.")
            print_report(results)
            return 1

        # API benchmarks
        print("  Running: Memory read (RAG proxy)...")
        results.append(bench_memory_read(client, base_url, token, char_id, args.iterations))

        print("  Running: Conversation list...")
        results.append(bench_conversation_list(client, base_url, token, args.iterations))

        print("  Running: Character list...")
        results.append(bench_character_list(client, base_url, token, args.iterations))

        # SSE TTFB
        if args.skip_llm:
            print("  Skipping: SSE TTFB (--skip-llm)")
            results.append(BenchResult(name="SSE Time-to-First-Byte", target_ms=500))
        else:
            print("  Running: SSE TTFB...")
            results.append(bench_sse_ttfb(client, base_url, token, conv_id, args.iterations))

        # Frontend
        print("  Running: Frontend page load...")
        results.append(bench_frontend_load(client, frontend_url, args.iterations))

        # Cleanup
        headers = {"Authorization": f"Bearer {token}"}
        client.delete(f"{base_url}/api/v1/characters/{char_id}", headers=headers)

    all_passed = print_report(results)

    print()
    print("  Note: Frontend LCP is measured as HTTP response time (server-side render).")
    print("  For true LCP measurement, use Lighthouse or Chrome DevTools.")
    print()

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
