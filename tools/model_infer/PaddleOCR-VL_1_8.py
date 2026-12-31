#!/usr/bin/env python3
"""PaddleOCR-VL-1.8 parameter-aligned multiprocess inference demo.

This script demonstrates OmniDocBench image inference with multiple processes.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import traceback
from multiprocessing import Queue, get_context
from pathlib import Path
from typing import Any

from paddleocr import PaddleOCRVL


DEFAULT_INPUT = "demo_data/omnidocbench_demo/images"
DEFAULT_OUTPUT = "output"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

# Parameter-aligned with the PaddleOCR-VL-1.8 reference configuration.
# Sampling, pixel limits, and page restructuring remain at pipeline defaults.
PREDICT_PARAMS: dict[str, Any] = {
    "use_doc_orientation_classify": False,
    "use_doc_unwarping": False,
    "use_layout_detection": True,
    "use_chart_recognition": False,
    "use_seal_recognition": False,
    "use_ocr_for_image_block": False,
    "layout_threshold": 0.3,
    "layout_nms": True,
    "use_layout_deform": True,
    "layout_deform_conf_thresh": 0.9,
    "layout_deform_min_roll": 2,
    "layout_deform_min_shear": 2,
    "layout_deform_min_keystone": 2,
    "format_block_content": False,
    "merge_layout_blocks": True,
    "markdown_ignore_labels": [],
    "use_crop_margin": False,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run PaddleOCR-VL-1.8 inference on a small image set."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(DEFAULT_INPUT),
        help="Input image file or directory.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(DEFAULT_OUTPUT),
        help="Directory for Markdown and optional JSON results.",
    )
    parser.add_argument(
        "--vllm-server-url",
        default=os.environ.get("VLLM_REC_SERVER_URL"),
        help=(
            "OpenAI-compatible vLLM server URL. Can also be set through "
            "VLLM_REC_SERVER_URL."
        ),
    )
    parser.add_argument(
        "--devices",
        default="gpu:0",
        help="Comma-separated Paddle devices, for example gpu:0,gpu:1.",
    )
    parser.add_argument(
        "--processes",
        type=int,
        default=2,
        help="Number of worker processes.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Process only the first N images; 0 means all.",
    )
    parser.add_argument(
        "--save-json",
        action="store_true",
        help="Also save pipeline JSON results for visualization or debugging.",
    )
    return parser.parse_args()


def collect_images(input_path: Path) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() not in IMAGE_SUFFIXES:
            raise ValueError(f"unsupported image type: {input_path}")
        return [input_path]
    if input_path.is_dir():
        return sorted(
            path
            for path in input_path.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        )
    raise FileNotFoundError(f"input path does not exist: {input_path}")


def result_paths(
    output_dir: Path,
    source: Path,
    page_index: int,
    page_count: int,
) -> tuple[Path, Path]:
    suffix = f"_{page_index}" if page_count > 1 else ""
    stem = f"{source.stem}{suffix}"
    return output_dir / f"{stem}.md", output_dir / f"{stem}.json"


def worker(
    task_queue: Queue,
    device: str,
    lock,
    output_dir: str,
    progress: dict,
    errors,
    save_json: bool,
    vllm_server_url: str,
) -> None:
    pipeline = PaddleOCRVL(
        pipeline_version="v1.8",
        vl_rec_backend="vllm-server",
        vl_rec_server_url=vllm_server_url,
        device=device,
    )
    output_root = Path(output_dir)

    while True:
        task = task_queue.get()
        if task is None:
            break

        source = Path(task)
        try:
            results = list(pipeline.predict(str(source), **PREDICT_PARAMS))
            if not results:
                raise RuntimeError("pipeline returned no results")

            for page_index, result in enumerate(results):
                md_path, json_path = result_paths(
                    output_root,
                    source,
                    page_index,
                    len(results),
                )
                result.save_to_markdown(str(md_path), pretty=False)
                if save_json:
                    result.save_to_json(str(json_path))

            with lock:
                progress["processed"] += 1
                progress["succeeded"] += 1
        except Exception as exc:
            errors.append(
                {
                    "file": source.name,
                    "device": device,
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc()[-4000:],
                }
            )
            with lock:
                progress["processed"] += 1
                progress["failed"] += 1


def main() -> None:
    args = parse_args()
    if not args.vllm_server_url:
        raise SystemExit(
            "set --vllm-server-url or the VLLM_REC_SERVER_URL environment variable"
        )
    if args.processes <= 0:
        raise SystemExit("--processes must be positive")

    devices = [value.strip() for value in args.devices.split(",") if value.strip()]
    if not devices:
        raise SystemExit("--devices must contain at least one device")

    images = collect_images(args.input)
    if args.limit > 0:
        images = images[:args.limit]
    if not images:
        raise SystemExit(f"no supported images found under {args.input}")

    args.output.mkdir(parents=True, exist_ok=True)
    run_config = {
        "input": str(args.input),
        "output": str(args.output),
        "devices": devices,
        "processes": args.processes,
        "predict_params": PREDICT_PARAMS,
        "save_json": args.save_json,
    }
    (args.output / "run_config.json").write_text(
        json.dumps(run_config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    ctx = get_context("spawn")
    manager = ctx.Manager()
    progress = manager.dict({
        "processed": 0,
        "succeeded": 0,
        "failed": 0,
    })
    errors = manager.list()
    task_queue = ctx.Queue()
    lock = ctx.Lock()

    for image_path in images:
        task_queue.put(str(image_path))
    for _ in range(args.processes):
        task_queue.put(None)

    processes = []
    for index in range(args.processes):
        process = ctx.Process(
            target=worker,
            args=(
                task_queue,
                devices[index % len(devices)],
                lock,
                str(args.output),
                progress,
                errors,
                args.save_json,
                args.vllm_server_url,
            ),
        )
        process.start()
        processes.append(process)

    while progress["processed"] < len(images):
        if not any(process.is_alive() for process in processes):
            break
        time.sleep(0.2)

    for process in processes:
        process.join()

    failures = list(errors)
    for process in processes:
        if process.exitcode not in (0, None):
            failures.append(
                {
                    "file": None,
                    "error": f"worker exited with code {process.exitcode}",
                }
            )

    summary = {
        "total": len(images),
        "processed": progress["processed"],
        "succeeded": progress["succeeded"],
        "failed": progress["failed"],
        "failures": failures,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if progress["processed"] != len(images) or failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
