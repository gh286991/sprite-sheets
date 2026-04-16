#!/usr/bin/env python3
"""
Generate images with Gemini image models and persist per-character metadata.

Features:
- stores each character in its own folder
- saves each image into that character's assets directory
- records usage/cost metadata per image
- appends a global JSONL usage log
- keeps a character manifest for dashboard use
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
from typing import Any


SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
CHARACTERS_ROOT = PROJECT_ROOT / "output" / "characters"
GLOBAL_LOG_PATH = CHARACTERS_ROOT / "usage-log.jsonl"

# Fallback if the CBC rate page is unavailable.
DEFAULT_TWD_RATE = 31.556
DEFAULT_TWD_RATE_DATE = "2026-04-16"

# Estimated prices from Google's Gemini pricing docs.
# https://ai.google.dev/gemini-api/docs/pricing
MODEL_PRICING: dict[str, dict[str, float]] = {
    "gemini-2.5-flash-image": {
        "input_per_million": 0.30,
        "output_text_per_million": 2.50,
        "output_image_per_million": 30.00,
    },
    "gemini-3.1-flash-image-preview": {
        "input_per_million": 0.50,
        "output_text_per_million": 3.00,
        "output_image_per_million": 60.00,
    },
    "gemini-3-pro-image-preview": {
        "input_per_million": 2.00,
        "output_text_per_million": 12.00,
        "output_image_per_million": 120.00,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Gemini images, organize them by character, and print USD/TWD cost."
    )
    parser.add_argument("prompt", nargs="?", help="Prompt text.")
    parser.add_argument(
        "--prompt-file",
        type=pathlib.Path,
        help="Read prompt text from a file instead of argv.",
    )
    parser.add_argument(
        "--character",
        required=True,
        help="Character name. Used as the dashboard grouping key and folder name.",
    )
    parser.add_argument(
        "--label",
        help="Human-readable label like concept, idle-sheet, walk-sheet, attack-sheet.",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.1-flash-image-preview",
        help="Gemini image model to use.",
    )
    parser.add_argument(
        "--reference",
        action="append",
        default=[],
        help="Reference image path. Can be passed multiple times.",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.6,
        help="Sampling temperature.",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        help="Optional explicit output file path. Default is character-scoped.",
    )
    parser.add_argument(
        "--usd-twd-rate",
        type=float,
        help="Override USD/TWD exchange rate instead of fetching the CBC rate.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the request payload and resolved output path without calling the API.",
    )
    parser.add_argument(
        "--text-response",
        action="store_true",
        help="Print any text parts returned by the model.",
    )
    return parser.parse_args()


def read_prompt(args: argparse.Namespace) -> str:
    if args.prompt_file:
        return args.prompt_file.read_text(encoding="utf-8").strip()
    if args.prompt:
        return args.prompt.strip()
    raise SystemExit("Provide a prompt or use --prompt-file.")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "character"


def ensure_file(path_str: str) -> pathlib.Path:
    path = pathlib.Path(path_str).expanduser().resolve()
    if not path.is_file():
        raise SystemExit(f"Reference image not found: {path}")
    return path


def guess_mime(path: pathlib.Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".png":
        return "image/png"
    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if suffix == ".webp":
        return "image/webp"
    raise SystemExit(f"Unsupported reference image type: {path.suffix}")


def build_payload(prompt: str, references: list[pathlib.Path], temperature: float) -> dict[str, Any]:
    parts: list[dict[str, Any]] = []
    for ref in references:
        data = base64.b64encode(ref.read_bytes()).decode("ascii")
        parts.append(
            {
                "inlineData": {
                    "mimeType": guess_mime(ref),
                    "data": data,
                }
            }
        )
    parts.append({"text": prompt})
    return {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "temperature": temperature,
        },
    }


def fetch_cbc_twd_rate() -> tuple[float, str, str]:
    try:
        result = subprocess.run(
            ["curl", "-fsSL", "https://www.cbc.gov.tw/en/mp-2.html"],
            check=True,
            capture_output=True,
            text=True,
        )
        text = result.stdout
        match = re.search(
            r"NT\$/US\$ Closing Rate\s+(\d{4}-\d{2}-\d{2})\s+([0-9]+\.[0-9]+)",
            text,
        )
        if match:
            return float(match.group(2)), match.group(1), "cbc.gov.tw"
    except Exception:
        pass

    return DEFAULT_TWD_RATE, DEFAULT_TWD_RATE_DATE, "cbc.gov.tw (fallback)"


def api_call(model: str, payload: dict[str, Any], api_key: str) -> dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps(payload, ensure_ascii=False)
    result = subprocess.run(
        [
            "curl",
            "-sS",
            "-X",
            "POST",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"x-goog-api-key: {api_key}",
            "-H",
            "User-Agent: gemini_image_gen.py",
            "--data-binary",
            "@-",
            url,
            "-w",
            "\n%{http_code}",
        ],
        input=body,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise SystemExit(result.stderr.strip() or "curl request failed")

    raw = result.stdout
    if "\n" not in raw:
        raise SystemExit("Unexpected API response format")

    response_text, http_code = raw.rsplit("\n", 1)
    status = int(http_code.strip())
    if status >= 400:
        message = response_text.strip()
        raise SystemExit(f"Gemini API error {status}: {message}")

    return json.loads(response_text)


def extract_text_parts(response: dict[str, Any]) -> list[str]:
    texts: list[str] = []
    for candidate in response.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            text = part.get("text")
            if text:
                texts.append(text)
    return texts


def mime_to_ext(mime: str) -> str:
    return {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
    }.get(mime, ".bin")


def png_dimensions(path: pathlib.Path) -> tuple[int, int] | None:
    try:
        data = path.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        width = int.from_bytes(data[16:20], "big")
        height = int.from_bytes(data[20:24], "big")
        return width, height
    except Exception:
        return None


def extract_image_parts(response: dict[str, Any]) -> list[tuple[str, bytes]]:
    images: list[tuple[str, bytes]] = []
    for candidate in response.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            inline_data = part.get("inlineData")
            if inline_data and inline_data.get("data"):
                mime = inline_data.get("mimeType", "image/png")
                images.append((mime, base64.b64decode(inline_data["data"])))
    return images


def resolve_character_paths(character_name: str) -> dict[str, pathlib.Path]:
    slug = slugify(character_name)
    root = CHARACTERS_ROOT / slug
    assets_dir = root / "assets"
    manifest_path = root / "character.json"
    assets_dir.mkdir(parents=True, exist_ok=True)
    return {
        "slug": pathlib.Path(slug),
        "root": root,
        "assets_dir": assets_dir,
        "manifest": manifest_path,
    }


def resolve_output_path(
    requested: pathlib.Path | None,
    character_name: str,
    label: str | None,
) -> pathlib.Path:
    if requested:
        path = requested.expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    paths = resolve_character_paths(character_name)
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    label_slug = slugify(label or "image")
    return paths["assets_dir"] / f"{timestamp}-{label_slug}.png"


def save_images(response: dict[str, Any], output_path: pathlib.Path) -> list[pathlib.Path]:
    images = extract_image_parts(response)
    if not images:
        raise SystemExit("No image returned by Gemini.")

    saved_paths: list[pathlib.Path] = []
    requested_ext = output_path.suffix.lower()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    for idx, (mime, data) in enumerate(images, start=1):
        ext = requested_ext or mime_to_ext(mime)
        if len(images) == 1:
            path = output_path if output_path.suffix else output_path.with_suffix(ext)
        else:
            path = output_path.with_name(f"{output_path.stem}-{idx}{ext}")
        path.write_bytes(data)
        saved_paths.append(path)

    return saved_paths


def extract_modality_counts(details: list[dict[str, Any]] | None) -> dict[str, int]:
    counts: dict[str, int] = {}
    if not details:
        return counts
    for detail in details:
        modality = str(detail.get("modality", "")).upper()
        token_count = int(detail.get("tokenCount", 0) or 0)
        if modality:
            counts[modality] = counts.get(modality, 0) + token_count
    return counts


def nearest_bucket_dimension(width: int, height: int) -> int:
    max_dim = max(width, height)
    if max_dim <= 512:
        return 512
    if max_dim <= 1024:
        return 1024
    if max_dim <= 2048:
        return 2048
    return 4096


def infer_image_output_tokens(model: str, saved_paths: list[pathlib.Path]) -> int:
    token_maps = {
        "gemini-2.5-flash-image": {1024: 1290},
        "gemini-3.1-flash-image-preview": {512: 747, 1024: 1120, 2048: 1680, 4096: 2520},
        "gemini-3-pro-image-preview": {1024: 1120, 2048: 1120, 4096: 2000},
    }
    model_map = token_maps.get(model)
    if not model_map:
        return 0

    total = 0
    for path in saved_paths:
        dims = png_dimensions(path)
        if not dims:
            continue
        bucket = nearest_bucket_dimension(*dims)
        if bucket in model_map:
            total += model_map[bucket]
        elif 1024 in model_map:
            scale = (bucket * bucket) / (1024 * 1024)
            total += math.ceil(model_map[1024] * scale)
    return total


def estimate_costs(
    response: dict[str, Any],
    model: str,
    saved_paths: list[pathlib.Path],
    twd_rate: float,
) -> dict[str, Any]:
    usage = response.get("usageMetadata") or {}
    pricing = MODEL_PRICING.get(model)
    if not pricing:
        return {
            "usage": usage,
            "cost_usd": None,
            "cost_twd": None,
            "estimated": True,
            "reason": f"No pricing table configured for model {model}",
        }

    prompt_tokens = int(usage.get("promptTokenCount", 0) or 0)
    candidate_tokens = int(usage.get("candidatesTokenCount", 0) or 0)
    prompt_detail_counts = extract_modality_counts(usage.get("promptTokensDetails"))
    candidate_detail_counts = extract_modality_counts(usage.get("candidatesTokensDetails"))

    output_text_tokens = candidate_detail_counts.get("TEXT", 0)
    output_image_tokens = candidate_detail_counts.get("IMAGE", 0)
    estimated = False

    if output_image_tokens == 0 and saved_paths:
        inferred = infer_image_output_tokens(model, saved_paths)
        if inferred:
            output_image_tokens = inferred
            estimated = True

    if output_text_tokens == 0 and candidate_tokens and output_image_tokens:
        output_text_tokens = max(0, candidate_tokens - output_image_tokens)
        if output_text_tokens:
            estimated = True

    input_cost_usd = (prompt_tokens / 1_000_000) * pricing["input_per_million"]
    output_text_cost_usd = (
        (output_text_tokens / 1_000_000) * pricing["output_text_per_million"]
    )
    output_image_cost_usd = (
        (output_image_tokens / 1_000_000) * pricing["output_image_per_million"]
    )
    total_usd = input_cost_usd + output_text_cost_usd + output_image_cost_usd
    total_twd = total_usd * twd_rate

    return {
        "usage": usage,
        "prompt_tokens": prompt_tokens,
        "candidate_tokens": candidate_tokens,
        "output_text_tokens": output_text_tokens,
        "output_image_tokens": output_image_tokens,
        "prompt_detail_counts": prompt_detail_counts,
        "candidate_detail_counts": candidate_detail_counts,
        "input_cost_usd": input_cost_usd,
        "output_text_cost_usd": output_text_cost_usd,
        "output_image_cost_usd": output_image_cost_usd,
        "cost_usd": total_usd,
        "cost_twd": total_twd,
        "estimated": estimated,
    }


def extract_seed(response: dict[str, Any]) -> int | None:
    if "seed" in response and isinstance(response["seed"], int):
        return response["seed"]
    if "generationSeed" in response and isinstance(response["generationSeed"], int):
        return response["generationSeed"]
    return None


def sha12(path: pathlib.Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest[:12]


def load_manifest(path: pathlib.Path, name: str, slug: str) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    timestamp = dt.datetime.now().isoformat(timespec="seconds")
    return {
        "name": name,
        "slug": slug,
        "seed": None,
        "createdAt": timestamp,
        "updatedAt": timestamp,
        "images": [],
    }


def sort_images(images: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(images, key=lambda item: item.get("createdAt", ""))


def append_log(path: pathlib.Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def relative_to_project(path: pathlib.Path) -> str:
    return str(path.resolve().relative_to(PROJECT_ROOT))


def update_manifest(
    manifest_path: pathlib.Path,
    character_name: str,
    label: str | None,
    prompt: str,
    model: str,
    references: list[pathlib.Path],
    response: dict[str, Any],
    saved_paths: list[pathlib.Path],
    cost_info: dict[str, Any],
    rate: float,
    rate_date: str,
    rate_source: str,
) -> dict[str, Any]:
    slug = slugify(character_name)
    manifest = load_manifest(manifest_path, character_name, slug)
    timestamp = dt.datetime.now().isoformat(timespec="seconds")
    provider_seed = extract_seed(response)

    if manifest.get("seed") is None and provider_seed is not None:
        manifest["seed"] = provider_seed

    images = manifest.get("images", [])
    for idx, saved_path in enumerate(saved_paths, start=1):
        dims = png_dimensions(saved_path)
        image_id = saved_path.stem
        cost_per_image_usd = None
        cost_per_image_twd = None
        if cost_info.get("cost_usd") is not None and saved_paths:
            cost_per_image_usd = cost_info["cost_usd"] / len(saved_paths)
            cost_per_image_twd = cost_info["cost_twd"] / len(saved_paths)

        image_record = {
            "id": image_id,
            "label": label or saved_path.stem,
            "createdAt": timestamp,
            "filename": saved_path.name,
            "relativePath": relative_to_project(saved_path),
            "width": dims[0] if dims else None,
            "height": dims[1] if dims else None,
            "model": model,
            "prompt": prompt,
            "seed": provider_seed,
            "seedAvailable": provider_seed is not None,
            "sha12": sha12(saved_path),
            "references": [relative_to_project(path) for path in references],
            "responseId": response.get("responseId"),
            "modelVersion": response.get("modelVersion"),
            "usageMetadata": response.get("usageMetadata"),
            "cost": {
                "usd": cost_per_image_usd,
                "twd": cost_per_image_twd,
                "estimated": cost_info.get("estimated", True),
                "rate": rate,
                "rateDate": rate_date,
                "rateSource": rate_source,
            },
            "sequenceIndex": idx,
        }
        images.append(image_record)

    manifest["images"] = sort_images(images)
    manifest["updatedAt"] = timestamp
    manifest["totalImages"] = len(manifest["images"])
    manifest["totalCostUsd"] = sum(
        image.get("cost", {}).get("usd") or 0 for image in manifest["images"]
    )
    manifest["totalCostTwd"] = sum(
        image.get("cost", {}).get("twd") or 0 for image in manifest["images"]
    )
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def print_summary(
    saved_paths: list[pathlib.Path],
    character_name: str,
    manifest_path: pathlib.Path,
    model: str,
    rate: float,
    rate_date: str,
    rate_source: str,
    cost_info: dict[str, Any],
) -> None:
    print(f"Character: {character_name}")
    print(f"Model: {model}")
    for path in saved_paths:
        print(f"Saved: {path}")
    print(f"Manifest: {manifest_path}")

    usage = cost_info.get("usage", {})
    if usage:
        print(
            "Usage:"
            f" prompt={cost_info.get('prompt_tokens', 0)}"
            f", candidates={cost_info.get('candidate_tokens', 0)}"
            f", image_out={cost_info.get('output_image_tokens', 0)}"
            f", text_out={cost_info.get('output_text_tokens', 0)}"
        )
    else:
        print("Usage: unavailable")

    print(f"USD/TWD rate: {rate:.3f} ({rate_date}, {rate_source})")
    if cost_info.get("cost_usd") is None:
        print("Cost: unavailable")
        return
    label = "estimated" if cost_info.get("estimated") else "computed"
    print(
        f"Cost ({label}): USD ${cost_info['cost_usd']:.6f} | TWD NT${cost_info['cost_twd']:.3f}"
    )


def main() -> None:
    args = parse_args()
    prompt = read_prompt(args)
    character_name = args.character.strip()
    references = [ensure_file(path) for path in args.reference]

    if args.usd_twd_rate is not None:
        twd_rate, rate_date, rate_source = (
            args.usd_twd_rate,
            dt.date.today().isoformat(),
            "manual override",
        )
    else:
        twd_rate, rate_date, rate_source = fetch_cbc_twd_rate()

    paths = resolve_character_paths(character_name)
    output_path = resolve_output_path(args.output, character_name, args.label)
    payload = build_payload(prompt, references, args.temperature)

    if args.dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=2)[:4000])
        print(f"Resolved output: {output_path}")
        print(f"Manifest: {paths['manifest']}")
        print(f"USD/TWD rate: {twd_rate:.3f} ({rate_date}, {rate_source})")
        return

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("Set GEMINI_API_KEY before running this script.")

    response = api_call(args.model, payload, api_key)
    saved_paths = save_images(response, output_path)
    cost_info = estimate_costs(response, args.model, saved_paths, twd_rate)
    manifest = update_manifest(
        paths["manifest"],
        character_name,
        args.label,
        prompt,
        args.model,
        references,
        response,
        saved_paths,
        cost_info,
        twd_rate,
        rate_date,
        rate_source,
    )

    global_log_entry = {
        "timestamp": dt.datetime.now().isoformat(timespec="seconds"),
        "character": {
            "name": manifest["name"],
            "slug": manifest["slug"],
            "seed": manifest.get("seed"),
        },
        "label": args.label,
        "model": args.model,
        "prompt": prompt,
        "references": [relative_to_project(path) for path in references],
        "savedPaths": [relative_to_project(path) for path in saved_paths],
        "responseId": response.get("responseId"),
        "modelVersion": response.get("modelVersion"),
        "usageMetadata": response.get("usageMetadata"),
        "cost": {
            "usd": cost_info.get("cost_usd"),
            "twd": cost_info.get("cost_twd"),
            "estimated": cost_info.get("estimated", True),
            "rate": twd_rate,
            "rateDate": rate_date,
            "rateSource": rate_source,
        },
    }
    append_log(GLOBAL_LOG_PATH, global_log_entry)

    print_summary(
        saved_paths,
        character_name,
        paths["manifest"],
        args.model,
        twd_rate,
        rate_date,
        rate_source,
        cost_info,
    )

    if args.text_response:
        text_parts = extract_text_parts(response)
        if text_parts:
            print("\nText response:")
            for text in text_parts:
                print(text)


if __name__ == "__main__":
    main()
