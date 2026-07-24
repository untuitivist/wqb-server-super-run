#!/usr/bin/env python3
"""Build and run WorldQuant BRAIN SUPER simulation batches safely."""

from __future__ import annotations

import argparse
import asyncio
import gc
import hashlib
import json
import os
import random
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence


APP_DIR = Path(__file__).resolve().parent
ASIAN_MAX_TRADE_REGIONS = {"ASI", "JPN", "HKG", "TWN", "KOR"}
ExpressionFactory = Callable[[], Sequence[str]]
Payload = dict[str, Any]


@dataclass(frozen=True)
class SettingsCatalog:
    selections: Mapping[str, Sequence[str]]
    regions: Sequence[str]
    universes: Mapping[str, Sequence[str]]
    delays: Mapping[str, Sequence[int]]
    neutralizations: Mapping[str, Sequence[str]]
    combos: Sequence[str]
    condition_functions: Sequence[Sequence[ExpressionFactory]]
    score_functions: Sequence[Sequence[ExpressionFactory]]


@dataclass(frozen=True)
class BuildConfig:
    batch_size: int = 100
    condition_pool_size: int = 1000
    score_pool_size: int = 100
    ownership_filter: str = "(own)"

    def validate(self, catalog: SettingsCatalog) -> None:
        if self.batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        if self.condition_pool_size < 1 or self.score_pool_size < 1:
            raise ValueError("condition and score pool sizes must be at least 1")
        if self.batch_size > self.condition_pool_size * self.score_pool_size:
            raise ValueError("batch_size exceeds the number of unique condition-score pairs")
        if not self.ownership_filter.strip():
            raise ValueError("ownership_filter must not be empty")
        if len(catalog.condition_functions) < 5:
            raise ValueError("at least five condition-function groups are required")
        if len(catalog.score_functions) < 5:
            raise ValueError("at least five score-function groups are required")
        if not catalog.combos:
            raise ValueError("at least one combo expression is required")


def load_settings() -> SettingsCatalog:
    """Import the local settings only after the random seed is configured."""
    from super_setting import (  # noqa: PLC0415
        combos,
        condition_functions,
        neutralization_lib,
        region_lib,
        score_functions,
        selections,
        super_delay_lib,
        universe_lib,
    )

    return SettingsCatalog(
        selections=selections,
        regions=region_lib,
        universes=universe_lib,
        delays=super_delay_lib,
        neutralizations=neutralization_lib,
        combos=combos,
        condition_functions=condition_functions,
        score_functions=score_functions,
    )


def _choice_from_factory(factory: ExpressionFactory) -> str:
    options = tuple(factory())
    if not options:
        raise ValueError(f"expression factory {factory.__name__!r} returned no options")
    return random.choice(options)


def _build_condition(catalog: SettingsCatalog, ownership_filter: str) -> tuple[str, str]:
    function_count = random.randint(5, min(20, len(catalog.condition_functions)))
    groups = random.sample(list(catalog.condition_functions), function_count)
    factories = [random.choice(group) for group in groups]
    parts = [_choice_from_factory(factory) for factory in factories]
    operator = random.choice(("&&", "||"))
    expression = f" {ownership_filter} && (" + f" {operator} ".join(parts) + ")"
    comment = "# condition_func_used: " + " ".join(factory.__name__ for factory in factories)
    return expression, comment


def _build_score(catalog: SettingsCatalog) -> tuple[str, str]:
    function_count = random.randint(5, len(catalog.score_functions))
    groups = random.sample(list(catalog.score_functions), function_count)
    factories = [random.choice(group) for group in groups]
    expression_parts: list[str] = []
    recorded_names: list[str] = []

    for index, factory in enumerate(factories):
        expression_part = _choice_from_factory(factory)
        operator = random.choice(("+", "-", "*", "/")) if index else None
        original_name = factory.__name__
        if operator in ("-", "/"):
            if "_pos" in original_name:
                recorded_name = original_name.replace("_pos", "_neg")
            elif "_neg" in original_name:
                recorded_name = original_name.replace("_neg", "_pos")
            else:
                recorded_name = original_name
        else:
            recorded_name = original_name

        expression_parts.append(
            f" {operator} {expression_part}" if operator else expression_part
        )
        recorded_names.append(recorded_name)

    comment = "# score_func_used: " + " ".join(recorded_names)
    return "".join(expression_parts), comment


def _generated_positive_selections(
    catalog: SettingsCatalog,
    config: BuildConfig,
) -> list[str]:
    conditions = [
        _build_condition(catalog, config.ownership_filter)
        for _ in range(config.condition_pool_size)
    ]
    scores = [_build_score(catalog) for _ in range(config.score_pool_size)]

    score_count = len(scores)
    pair_count = len(conditions) * score_count
    pair_indices = random.sample(range(pair_count), config.batch_size)
    generated: list[str] = []
    for pair_index in pair_indices:
        condition_index, score_index = divmod(pair_index, score_count)
        condition_expression, condition_comment = conditions[condition_index]
        score_expression, score_comment = scores[score_index]
        generated.append(
            f"{condition_comment}\n{score_comment}\n"
            f"condition = {condition_expression};\n"
            f"score = {score_expression};\n"
            "if_else(condition, score, nan)"
        )
    return generated


def _region_options(catalog: SettingsCatalog) -> list[tuple[str, int, str]]:
    options: list[tuple[str, int, str]] = []
    for region in catalog.regions:
        try:
            delays = catalog.delays[region]
            universes = catalog.universes[region]
            neutralizations = catalog.neutralizations[region]
        except KeyError as exc:
            raise ValueError(f"settings are incomplete for region {region!r}") from exc
        if not delays or not universes or not neutralizations:
            raise ValueError(f"settings contain an empty option list for region {region!r}")
        options.extend((region, delay, universe) for delay in delays for universe in universes)
    if not options:
        raise ValueError("no region-delay-universe combinations are available")
    return options


def _selection_limits(region: str, ownership_filter: str) -> Sequence[int]:
    if ownership_filter.strip() == "(own)":
        return (10, 15, 20, 25, 30)
    if region == "GLB":
        return (50, 100, 150, 200, 250, 300)
    return (16, 32, 64, 96, 128, 192, 256, 384, 512)


def build_batch(catalog: SettingsCatalog, config: BuildConfig) -> list[Payload]:
    """Create one batch without mutating the imported settings catalog."""
    config.validate(catalog)
    generated_positive = _generated_positive_selections(catalog, config)
    selection_pools = {name: list(values) for name, values in catalog.selections.items()}
    selection_pools.setdefault("POSITIVE", []).extend(generated_positive)
    active_handlings = tuple(name for name, values in selection_pools.items() if values)
    if not active_handlings:
        raise ValueError("no non-empty selection handling is available")

    region_options = _region_options(catalog)
    payloads: list[Payload] = []
    for _ in range(config.batch_size):
        region, delay, universe = random.choice(region_options)
        neutralization = random.choice(catalog.neutralizations[region])
        selection_handling = random.choice(active_handlings)
        selection = random.choice(selection_pools[selection_handling])
        selection_limit = random.choice(_selection_limits(region, config.ownership_filter))
        max_trade = "ON" if region in ASIAN_MAX_TRADE_REGIONS else random.choice(("ON", "OFF"))

        payloads.append(
            {
                "type": "SUPER",
                "settings": {
                    "nanHandling": "OFF",
                    "instrumentType": "EQUITY",
                    "delay": delay,
                    "universe": universe,
                    "truncation": 0.01,
                    "unitHandling": "VERIFY",
                    "selectionLimit": selection_limit,
                    "selectionHandling": selection_handling,
                    "pasteurization": "ON",
                    "region": region,
                    "language": "FASTEXPR",
                    "decay": 0,
                    "neutralization": neutralization,
                    "visualization": False,
                    "testPeriod": "P0Y",
                    "maxTrade": max_trade,
                },
                "combo": random.choice(catalog.combos),
                "selection": selection,
            }
        )

    random.shuffle(payloads)
    validate_batch(payloads, config.batch_size)
    return payloads


def validate_batch(payloads: Sequence[Payload], expected_size: int) -> None:
    if len(payloads) != expected_size:
        raise ValueError(f"expected {expected_size} payloads, got {len(payloads)}")
    required_settings = {
        "nanHandling",
        "instrumentType",
        "delay",
        "universe",
        "truncation",
        "unitHandling",
        "selectionLimit",
        "selectionHandling",
        "pasteurization",
        "region",
        "language",
        "decay",
        "neutralization",
        "visualization",
        "testPeriod",
        "maxTrade",
    }
    for index, payload in enumerate(payloads):
        if payload.get("type") != "SUPER":
            raise ValueError(f"payload {index} has an invalid type")
        if not isinstance(payload.get("selection"), str) or not payload["selection"]:
            raise ValueError(f"payload {index} has an invalid selection")
        if not isinstance(payload.get("combo"), str) or not payload["combo"]:
            raise ValueError(f"payload {index} has an invalid combo")
        settings = payload.get("settings")
        if not isinstance(settings, dict) or set(settings) != required_settings:
            raise ValueError(f"payload {index} has an invalid settings schema")
    json.dumps(payloads, ensure_ascii=False, allow_nan=False)


def summarize_batch(
    payloads: Sequence[Payload],
    *,
    batch_number: int,
    generation_seconds: float,
    mode: str,
    seed: int | None,
) -> dict[str, Any]:
    compact = json.dumps(
        payloads,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return {
        "event": "batch_built",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "batch": batch_number,
        "payloads": len(payloads),
        "generation_seconds": round(generation_seconds, 6),
        "serialized_bytes": len(compact),
        "sha256": hashlib.sha256(compact).hexdigest(),
        "regions": dict(sorted(Counter(item["settings"]["region"] for item in payloads).items())),
        "selection_handlings": dict(
            sorted(Counter(item["settings"]["selectionHandling"] for item in payloads).items())
        ),
        "seed": seed,
    }


def _write_payloads(path: Path, payloads: Sequence[Payload]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(payloads, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def _emit(event: Mapping[str, Any]) -> None:
    print(json.dumps(event, ensure_ascii=False, sort_keys=True), flush=True)


def _response_counts(responses: Sequence[Any]) -> dict[str, int]:
    counts = Counter()
    for response in responses:
        if isinstance(response, BaseException):
            counts["exceptions"] += 1
        elif response is None:
            counts["empty"] += 1
        elif getattr(response, "ok", False):
            counts["successful"] += 1
        else:
            counts["failed"] += 1
    return dict(sorted(counts.items()))


def _load_credentials(
    env_file: Path,
    *,
    credentials_stdin: bool = False,
) -> tuple[str, str]:
    if credentials_stdin:
        raw = sys.stdin.readline(64 * 1024 + 1)
        if not raw or len(raw.encode("utf-8")) > 64 * 1024:
            raise RuntimeError("credential pipe payload is missing or too large")
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("credential pipe payload is invalid") from exc
        if not isinstance(value, dict):
            raise RuntimeError("credential pipe payload must be an object")
        email = value.get("email", "")
        password = value.get("password", "")
        if not isinstance(email, str) or not isinstance(password, str):
            raise RuntimeError("credential pipe fields must be text")
        email = email.strip()
        raw = ""
        value = {}
    else:
        from dotenv import load_dotenv  # noqa: PLC0415

        load_dotenv(env_file, override=False)
        email = os.getenv("EMAIL", "").strip()
        password = os.getenv("PASSWORD", "")
    if not email or not password:
        raise RuntimeError("EMAIL and PASSWORD must be supplied for live mode")
    return email, password


def _authenticate(
    auth_timeout: float,
    env_file: Path,
    *,
    credentials_stdin: bool = False,
) -> Any:
    from wqb import WQBSession  # noqa: PLC0415

    session = WQBSession(
        _load_credentials(env_file, credentials_stdin=credentials_stdin)
    )
    try:
        response = session.auth_request(timeout=auth_timeout)
        if not response.ok:
            raise RuntimeError(f"BRAIN authentication failed with HTTP {response.status_code}")
    except Exception:
        session.close()
        raise
    _emit({"event": "authenticated", "status_code": response.status_code})
    return session


def run_dry(
    catalog: SettingsCatalog,
    config: BuildConfig,
    *,
    max_batches: int,
    seed: int | None,
    output: Path | None,
) -> int:
    if max_batches == 0:
        raise ValueError("dry-run mode requires a finite max_batches value")
    if output is not None and max_batches != 1:
        raise ValueError("--output can only be used with exactly one dry-run batch")

    for batch_number in range(1, max_batches + 1):
        started = time.perf_counter()
        payloads = build_batch(catalog, config)
        summary = summarize_batch(
            payloads,
            batch_number=batch_number,
            generation_seconds=time.perf_counter() - started,
            mode="dry-run",
            seed=seed,
        )
        if output is not None:
            _write_payloads(output, payloads)
            summary["output"] = str(output.resolve())
        _emit(summary)
        del payloads
    return 0


def run_live(
    catalog: SettingsCatalog,
    config: BuildConfig,
    *,
    concurrency: int,
    max_batches: int,
    batch_interval: float,
    auth_timeout: float,
    env_file: Path,
    seed: int | None,
    credentials_stdin: bool = False,
) -> int:
    session = _authenticate(
        auth_timeout,
        env_file,
        credentials_stdin=credentials_stdin,
    )
    batch_number = 0
    try:
        while max_batches == 0 or batch_number < max_batches:
            batch_number += 1
            started = time.perf_counter()
            payloads = build_batch(catalog, config)
            _emit(
                summarize_batch(
                    payloads,
                    batch_number=batch_number,
                    generation_seconds=time.perf_counter() - started,
                    mode="live",
                    seed=seed,
                )
            )
            try:
                responses = asyncio.run(
                    session.concurrent_simulate(
                        payloads,
                        concurrency,
                        return_exceptions=True,
                        log=None,
                    )
                )
            except Exception as exc:
                _emit(
                    {
                        "event": "batch_error",
                        "batch": batch_number,
                        "error_type": type(exc).__name__,
                    }
                )
                if max_batches != 0 and batch_number >= max_batches:
                    return 1
            else:
                _emit(
                    {
                        "event": "batch_finished",
                        "batch": batch_number,
                        "responses": _response_counts(responses),
                    }
                )
                del responses
            finally:
                del payloads
                gc.collect()

            if max_batches == 0 or batch_number < max_batches:
                time.sleep(batch_interval)
    finally:
        session.close()
    return 0


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return default if value is None else int(value)


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return default if value is None else float(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="build and validate without network access")
    mode.add_argument("--live", action="store_true", help="authenticate and submit simulations")
    parser.add_argument("--batch-size", type=int, default=_env_int("SUPER_RUN_BATCH_SIZE", 100))
    parser.add_argument(
        "--condition-pool-size",
        type=int,
        default=_env_int("SUPER_RUN_CONDITION_POOL_SIZE", 1000),
    )
    parser.add_argument(
        "--score-pool-size",
        type=int,
        default=_env_int("SUPER_RUN_SCORE_POOL_SIZE", 100),
    )
    parser.add_argument(
        "--ownership-filter",
        default=os.getenv("SUPER_RUN_OWNERSHIP_FILTER", "(own)"),
    )
    parser.add_argument("--concurrency", type=int, default=_env_int("SUPER_RUN_CONCURRENCY", 3))
    parser.add_argument("--max-batches", type=int, default=_env_int("SUPER_RUN_MAX_BATCHES", 1))
    parser.add_argument(
        "--batch-interval",
        type=float,
        default=_env_float("SUPER_RUN_BATCH_INTERVAL", 30.0),
    )
    parser.add_argument(
        "--auth-timeout",
        type=float,
        default=_env_float("SUPER_RUN_AUTH_TIMEOUT", 30.0),
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(os.getenv("SUPER_RUN_ENV_FILE", APP_DIR / ".env")),
        help="dotenv file used only by live mode",
    )
    parser.add_argument(
        "--credentials-stdin",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--output", type=Path, default=None, help="write one dry-run batch as UTF-8 JSON")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if not 1 <= args.concurrency <= 10:
            raise ValueError("concurrency must be between 1 and 10")
        if args.max_batches < 0:
            raise ValueError("max_batches must be zero or greater")
        if args.batch_interval < 0:
            raise ValueError("batch_interval must be zero or greater")
        if args.auth_timeout <= 0:
            raise ValueError("auth_timeout must be greater than zero")

        random.seed(args.seed)
        catalog = load_settings()
        config = BuildConfig(
            batch_size=args.batch_size,
            condition_pool_size=args.condition_pool_size,
            score_pool_size=args.score_pool_size,
            ownership_filter=args.ownership_filter,
        )
        config.validate(catalog)
        if args.live:
            if args.output is not None:
                raise ValueError("--output is only available in dry-run mode")
            return run_live(
                catalog,
                config,
                concurrency=args.concurrency,
                max_batches=args.max_batches,
                batch_interval=args.batch_interval,
                auth_timeout=args.auth_timeout,
                env_file=args.env_file,
                seed=args.seed,
                credentials_stdin=args.credentials_stdin,
            )
        if args.credentials_stdin:
            raise ValueError("--credentials-stdin is only available in live mode")
        return run_dry(
            catalog,
            config,
            max_batches=args.max_batches,
            seed=args.seed,
            output=args.output,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        _emit({"event": "fatal", "error": str(exc), "error_type": type(exc).__name__})
        return 2
    except KeyboardInterrupt:
        _emit({"event": "stopped", "reason": "keyboard_interrupt"})
        return 130


if __name__ == "__main__":
    sys.exit(main())
