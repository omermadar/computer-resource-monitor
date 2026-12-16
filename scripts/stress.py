#!/usr/bin/env python3
"""Cross-platform controlled CPU and RAM load generator for anomaly demos."""

from __future__ import annotations

import argparse
import multiprocessing
import time


def _burn_cpu(stop_time: float) -> None:
    x = 0.0
    while time.monotonic() < stop_time:
        x = (x + 1.234567) * 0.999999
        if x > 1e6:
            x = 0.0


def _allocate_ram(ram_mb: int) -> list[bytearray]:
    if ram_mb <= 0:
        return []
    blocks: list[bytearray] = []
    chunk_bytes = 1024 * 1024  # 1 MB chunks
    page_stride = 4096
    for _ in range(ram_mb):
        buf = bytearray(chunk_bytes)
        # Touch one byte per OS memory page so RSS actually commits across OSes.
        for offset in range(0, chunk_bytes, page_stride):
            buf[offset] = 1
        blocks.append(buf)
    return blocks


def main() -> None:
    parser = argparse.ArgumentParser(description="Controlled CPU & RAM stress generator.")
    parser.add_argument("--cores", type=int, default=1, help="Number of CPU worker processes (0 for RAM only).")
    parser.add_argument("--ram-mb", type=int, default=0, help="RAM to allocate and commit in MB.")
    parser.add_argument("--duration", type=int, default=15, help="Duration in seconds.")
    args = parser.parse_args()

    stop_time = time.monotonic() + max(args.duration, 1)
    held_blocks = _allocate_ram(max(args.ram_mb, 0))
    workers: list[multiprocessing.Process] = []

    print(f"Stress starting: cores={args.cores}, ram_mb={args.ram_mb}, duration={args.duration}s")
    for _ in range(max(args.cores, 0)):
        proc = multiprocessing.Process(target=_burn_cpu, args=(stop_time,), daemon=True)
        proc.start()
        workers.append(proc)

    try:
        while time.monotonic() < stop_time:
            time.sleep(0.25)
    except KeyboardInterrupt:
        pass
    finally:
        for proc in workers:
            if proc.is_alive():
                proc.terminate()
            proc.join(timeout=1.0)
        held_blocks.clear()
        print("Stress finished.")


if __name__ == "__main__":
    main()
