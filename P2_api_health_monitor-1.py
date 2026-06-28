"""
API Health Monitor
==================
Monitors multiple public APIs for:
- Response status (up/down)
- Response time (ms)
- Error detection & logging
- Auto-generates health report

Author: Thiruloshini Arasalingam
GitHub: github.com/thiruloshini
"""

import requests
import time
import csv
import os
import json
from datetime import datetime
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np

# ── APIs to monitor ───────────────────────────────────────────
APIS = [
    {"name": "JSONPlaceholder",  "url": "https://jsonplaceholder.typicode.com/posts/1"},
    {"name": "Open Meteo",       "url": "https://api.open-meteo.com/v1/forecast?latitude=13.08&longitude=80.27&current_weather=true"},
    {"name": "HTTPBin Status",   "url": "https://httpbin.org/status/200"},
    {"name": "IP API",           "url": "https://api.ipify.org?format=json"},
    {"name": "Broken API (test)","url": "https://httpbin.org/status/503"},   # Intentional failure
]

LOG_FILE    = "output/api_health_log.csv"
REPORT_FILE = "output/api_health_report.png"
ROUNDS      = 3      # How many check rounds
INTERVAL    = 2      # Seconds between rounds

# ── Core monitor ──────────────────────────────────────────────
def check_api(api):
    """Ping one API endpoint and return metrics."""
    result = {
        "timestamp":     datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "api_name":      api["name"],
        "url":           api["url"],
        "status_code":   None,
        "response_ms":   None,
        "is_up":         False,
        "error":         "",
    }
    try:
        start = time.time()
        resp  = requests.get(api["url"], timeout=5)
        elapsed = round((time.time() - start) * 1000, 1)

        result["status_code"] = resp.status_code
        result["response_ms"] = elapsed
        result["is_up"]       = resp.status_code == 200
        if resp.status_code != 200:
            result["error"] = f"HTTP {resp.status_code}"
    except requests.exceptions.ConnectionError:
        result["error"] = "Connection Error"
    except requests.exceptions.Timeout:
        result["error"] = "Timeout"
    except Exception as e:
        result["error"] = str(e)
    return result

def run_monitoring(rounds=ROUNDS, interval=INTERVAL):
    """Run monitoring for N rounds across all APIs."""
    os.makedirs("output", exist_ok=True)
    all_results = []

    print("=" * 58)
    print("   API HEALTH MONITOR — Thiruloshini Arasalingam")
    print("=" * 58)

    for r in range(1, rounds + 1):
        print(f"\n🔄 Round {r}/{rounds}  —  {datetime.now().strftime('%H:%M:%S')}")
        print(f"  {'API':<22} {'Status':>7} {'Time (ms)':>10} {'Up?':>5}")
        print(f"  {'-'*22} {'-'*7} {'-'*10} {'-'*5}")

        for api in APIS:
            res = check_api(api)
            all_results.append(res)

            status_str = str(res["status_code"]) if res["status_code"] else "ERR"
            time_str   = f"{res['response_ms']} ms" if res["response_ms"] else "—"
            up_str     = "✅" if res["is_up"] else "❌"
            err_note   = f"  ⚠ {res['error']}" if res["error"] else ""

            print(f"  {res['api_name']:<22} {status_str:>7} {time_str:>10} {up_str:>5}{err_note}")

        if r < rounds:
            print(f"\n  ⏳ Next check in {interval}s...")
            time.sleep(interval)

    # Save log CSV
    with open(LOG_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=all_results[0].keys())
        writer.writeheader()
        writer.writerows(all_results)

    print(f"\n📁 Log saved → {LOG_FILE}")
    return all_results

def generate_report(all_results):
    """Generate a visual health report."""
    import pandas as pd
    df = pd.DataFrame(all_results)

    up_counts   = df.groupby("api_name")["is_up"].sum()
    total_calls = df.groupby("api_name")["is_up"].count()
    uptime_pct  = (up_counts / total_calls * 100).round(1)

    avg_resp = df[df["is_up"]].groupby("api_name")["response_ms"].mean().round(1)

    # ── Plot ──────────────────────────────────────────────────
    fig = plt.figure(figsize=(14, 7))
    fig.patch.set_facecolor("#0f0f1a")
    gs  = gridspec.GridSpec(1, 2, figure=fig, wspace=0.35)

    BG    = "#1a1a2e"
    TXT   = "#e0e0e0"
    GREEN = "#4ecdc4"
    RED   = "#e94560"
    GOLD  = "#f7b731"

    def style(ax, title):
        ax.set_facecolor(BG)
        ax.set_title(title, color=TXT, fontsize=10, fontweight="bold", pad=8)
        ax.tick_params(colors=TXT, labelsize=8)
        for s in ax.spines.values(): s.set_edgecolor("#333355")

    # Uptime %
    ax1  = fig.add_subplot(gs[0])
    cols = [GREEN if v == 100 else (GOLD if v >= 50 else RED) for v in uptime_pct.values]
    bars = ax1.barh(uptime_pct.index, uptime_pct.values, color=cols, height=0.5)
    for bar, val in zip(bars, uptime_pct.values):
        ax1.text(val + 0.5, bar.get_y() + bar.get_height()/2,
                 f"{val}%", va="center", color=TXT, fontsize=8)
    ax1.set_xlim(0, 115)
    ax1.axvline(100, color=GREEN, linestyle="--", linewidth=0.8, alpha=0.5)
    style(ax1, "🟢 API Uptime %")
    ax1.set_xlabel("Uptime %", color=TXT, fontsize=8)

    # Avg response time
    ax2 = fig.add_subplot(gs[1])
    if not avg_resp.empty:
        resp_cols = [GREEN if v < 300 else (GOLD if v < 800 else RED)
                     for v in avg_resp.values]
        bars2 = ax2.bar(avg_resp.index, avg_resp.values, color=resp_cols,
                        width=0.5, edgecolor="none")
        for bar, val in zip(bars2, avg_resp.values):
            ax2.text(bar.get_x() + bar.get_width()/2, val + 5,
                     f"{val}ms", ha="center", color=TXT, fontsize=8)
        ax2.set_xticklabels(avg_resp.index, rotation=20, ha="right")
    style(ax2, "⏱ Avg Response Time (ms)")
    ax2.set_ylabel("ms", color=TXT, fontsize=8)

    fig.suptitle("API Health Monitor — Status Report",
                 color=TXT, fontsize=13, fontweight="bold", y=1.01)

    plt.savefig(REPORT_FILE, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    print(f"📊 Report saved → {REPORT_FILE}")

    # Summary
    print("\n── SUMMARY ──────────────────────────────────────────")
    print(f"  APIs Monitored : {len(APIS)}")
    print(f"  Total Checks   : {len(all_results)}")
    fully_up = (uptime_pct == 100).sum()
    print(f"  Fully Up (100%): {fully_up}/{len(APIS)}")
    print(f"  Best Response  : {avg_resp.idxmin()} ({avg_resp.min()} ms)" if not avg_resp.empty else "")
    print("=" * 58)

if __name__ == "__main__":
    results = run_monitoring()
    generate_report(results)
