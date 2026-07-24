#!/usr/bin/env python3
"""Encrypt credentials and control super_run.py as a background process."""

from __future__ import annotations

import argparse
import contextlib
import getpass
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import queue
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Mapping, Sequence

from dotenv import dotenv_values

from credential_store import (
    CredentialStoreError,
    Credentials,
    mask_password,
    read_credential_file,
    write_credential_file,
)


APP_DIR = Path(__file__).resolve().parent
DEFAULT_CREDENTIAL_FILE = APP_DIR / ".credentials.enc"
DEFAULT_RUNTIME_DIR = APP_DIR / ".super-run"
MASTER_KEY_ENV = "SUPER_RUN_MASTER_KEY"
MASTER_KEY_FILE_ENV = "SUPER_RUN_MASTER_KEY_FILE"
STATE_VERSION = 1
DEFAULT_LOG_MAX_BYTES = 10 * 1024 * 1024
DEFAULT_LOG_BACKUPS = 3
STARTUP_TIMEOUT_SECONDS = 15.0
STOP_GRACE_SECONDS = 30.0
TERMINATE_GRACE_SECONDS = 10.0
MAX_CREDENTIAL_PIPE_BYTES = 64 * 1024
MAX_MASTER_KEY_FILE_BYTES = 4 * 1024


class ControlError(RuntimeError):
    """Raised when a background lifecycle operation cannot be completed safely."""


def _utc_timestamp() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def _emit(event: str, **fields: Any) -> None:
    print(
        json.dumps({"event": event, **fields}, ensure_ascii=False, sort_keys=True),
        flush=True,
    )


def _runtime_paths(runtime_dir: Path) -> tuple[Path, Path, Path]:
    runtime_dir = runtime_dir.resolve()
    return runtime_dir, runtime_dir / "state.json", runtime_dir / "super-run.log"


def _prepare_runtime_dir(runtime_dir: Path) -> None:
    runtime_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        runtime_dir.chmod(0o700)


def _atomic_write_json(path: Path, value: Mapping[str, Any]) -> None:
    serialized = (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary_path = Path(temporary_name)
    try:
        if os.name != "nt":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = -1
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        if os.name != "nt":
            path.chmod(0o600)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if temporary_path.exists():
            temporary_path.unlink()


def _read_state(state_path: Path) -> dict[str, Any]:
    if not state_path.is_file():
        return {"version": STATE_VERSION, "status": "never_started"}
    try:
        value = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ControlError(f"invalid runtime state file: {state_path}") from exc
    if not isinstance(value, dict) or value.get("version") != STATE_VERSION:
        raise ControlError(f"unsupported runtime state file: {state_path}")
    return value


@contextlib.contextmanager
def _state_lock(runtime_dir: Path):
    _prepare_runtime_dir(runtime_dir)
    lock_path = runtime_dir / "control.lock"
    with lock_path.open("a+b") as handle:
        if os.name != "nt":
            lock_path.chmod(0o600)
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        else:
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _pid_alive(pid: object) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        process = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not process:
            return False
        try:
            exit_code = wintypes.DWORD()
            if not ctypes.windll.kernel32.GetExitCodeProcess(process, ctypes.byref(exit_code)):
                return False
            return exit_code.value == 259
        finally:
            ctypes.windll.kernel32.CloseHandle(process)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    proc_stat = Path(f"/proc/{pid}/stat")
    if proc_stat.is_file():
        with contextlib.suppress(OSError, IndexError):
            if proc_stat.read_text(encoding="utf-8").split()[2] == "Z":
                return False
    return True


def _supervisor_alive(state: Mapping[str, Any]) -> bool:
    pid = state.get("supervisor_pid")
    if not _pid_alive(pid):
        return False
    if os.name != "nt" and Path(f"/proc/{pid}/cmdline").is_file():
        try:
            command_line = Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            return False
        run_id = str(state.get("run_id", "")).encode("utf-8")
        return b"super_runctl.py" in command_line and b"--_supervise" in command_line and run_id in command_line
    return True


def _credential_pipe_payload(credentials: Credentials) -> bytes:
    return (
        json.dumps(credentials.as_dict(), ensure_ascii=False, separators=(",", ":"))
        + "\n"
    ).encode("utf-8")


def _background_creation_options() -> dict[str, Any]:
    if os.name == "nt":
        return {
            "creationflags": (
                subprocess.CREATE_NEW_PROCESS_GROUP
                | subprocess.DETACHED_PROCESS
                | subprocess.CREATE_NO_WINDOW
            )
        }
    return {"start_new_session": True}


def _reap_process(process: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(OSError, ValueError):
        process.wait()


def start_background(
    credentials: Credentials,
    *,
    runtime_dir: Path,
    runner_command: Sequence[str],
    log_max_bytes: int = DEFAULT_LOG_MAX_BYTES,
    log_backups: int = DEFAULT_LOG_BACKUPS,
    startup_timeout: float = STARTUP_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Start a detached supervisor and wait for its runner startup handshake."""
    credentials.validate()
    if log_max_bytes <= 0 or log_backups < 0:
        raise ControlError("log rotation values must be positive")
    runtime_dir, state_path, log_path = _runtime_paths(runtime_dir)
    _prepare_runtime_dir(runtime_dir)
    run_id = secrets.token_hex(16)
    with _state_lock(runtime_dir):
        previous = _read_state(state_path)
        if previous.get("status") in {"starting", "running", "stopping"} and _supervisor_alive(previous):
            raise ControlError(
                f"super-run is already active with supervisor PID {previous.get('supervisor_pid')}"
            )
        state: dict[str, Any] = {
            "version": STATE_VERSION,
            "status": "starting",
            "run_id": run_id,
            "requested_at": _utc_timestamp(),
            "supervisor_pid": None,
            "runner_pid": None,
            "runner_command": list(runner_command),
            "log_file": str(log_path),
            "log_max_bytes": log_max_bytes,
            "log_backups": log_backups,
            "stop_requested": False,
        }
        _atomic_write_json(state_path, state)

    supervisor_command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--_supervise",
        "--runtime-dir",
        str(runtime_dir),
        "--run-id",
        run_id,
    ]
    child_environment = os.environ.copy()
    for name in (MASTER_KEY_ENV, "EMAIL", "PASSWORD"):
        child_environment.pop(name, None)
    process = subprocess.Popen(
        supervisor_command,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=APP_DIR,
        env=child_environment,
        close_fds=True,
        **_background_creation_options(),
    )
    threading.Thread(
        target=_reap_process,
        args=(process,),
        name=f"super-run-supervisor-{run_id[:8]}",
        daemon=True,
    ).start()
    try:
        payload = _credential_pipe_payload(credentials)
        assert process.stdin is not None
        process.stdin.write(payload)
        process.stdin.flush()
        process.stdin.close()
        payload = b""
    except BaseException:
        process.terminate()
        raise

    with _state_lock(runtime_dir):
        current = _read_state(state_path)
        if current.get("run_id") == run_id and current.get("status") == "starting":
            current["supervisor_pid"] = process.pid
            _atomic_write_json(state_path, current)

    deadline = time.monotonic() + startup_timeout
    while time.monotonic() < deadline:
        current = _read_state(state_path)
        if current.get("run_id") != run_id:
            raise ControlError("runtime state changed during startup")
        if current.get("status") == "running":
            return current
        if current.get("status") == "failed":
            raise ControlError(str(current.get("error", "background startup failed")))
        if process.poll() is not None:
            raise ControlError(
                str(current.get("error", f"supervisor exited with code {process.returncode}"))
            )
        time.sleep(0.1)
    with contextlib.suppress(OSError):
        process.terminate()
    raise ControlError(f"background startup timed out; inspect {log_path}")


def _request_process_stop(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        try:
            process.send_signal(signal.CTRL_BREAK_EVENT)
        except (OSError, ValueError):
            process.terminate()
    else:
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            return


def _terminate_process(process: subprocess.Popen[str], *, force: bool = False) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        process.kill() if force else process.terminate()
        return
    try:
        os.killpg(process.pid, signal.SIGKILL if force else signal.SIGTERM)
    except ProcessLookupError:
        return


def _configure_log(path: Path, max_bytes: int, backups: int, run_id: str) -> logging.Logger:
    logger = logging.getLogger(f"super-run.background.{run_id}")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.INFO)
    handler = RotatingFileHandler(
        path,
        maxBytes=max_bytes,
        backupCount=backups,
        encoding="utf-8",
    )
    if os.name != "nt":
        path.chmod(0o600)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    return logger


def _log_control_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    logger.info(
        json.dumps(
            {"event": event, "timestamp": _utc_timestamp(), **fields},
            ensure_ascii=False,
            sort_keys=True,
        )
    )


def _update_run_state(runtime_dir: Path, run_id: str, **updates: Any) -> dict[str, Any]:
    _, state_path, _ = _runtime_paths(runtime_dir)
    with _state_lock(runtime_dir):
        state = _read_state(state_path)
        if state.get("run_id") != run_id:
            raise ControlError("runtime state belongs to a different run")
        state.update(updates)
        _atomic_write_json(state_path, state)
        return state


def _supervise(runtime_dir: Path, run_id: str) -> int:
    runtime_dir, state_path, log_path = _runtime_paths(runtime_dir)
    runner: subprocess.Popen[str] | None = None
    logger: logging.Logger | None = None
    stop_event = threading.Event()
    stop_requested = False
    stop_requested_at: float | None = None
    terminated_at: float | None = None

    def on_signal(_signum, _frame) -> None:
        stop_event.set()

    for signal_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, signal_name):
            with contextlib.suppress(ValueError, OSError):
                signal.signal(getattr(signal, signal_name), on_signal)

    try:
        state = _read_state(state_path)
        if state.get("run_id") != run_id or state.get("status") != "starting":
            raise ControlError("supervisor startup state is missing or stale")
        credential_line = sys.stdin.buffer.readline(MAX_CREDENTIAL_PIPE_BYTES + 1)
        if not credential_line or len(credential_line) > MAX_CREDENTIAL_PIPE_BYTES:
            raise ControlError("credential pipe payload is missing or too large")
        try:
            credential_value = json.loads(credential_line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ControlError("credential pipe payload is invalid") from exc
        if not isinstance(credential_value, dict):
            raise ControlError("credential pipe payload must be an object")
        email = credential_value.get("email")
        password = credential_value.get("password")
        if not isinstance(email, str) or not isinstance(password, str):
            raise ControlError("credential pipe fields must be text")
        credentials = Credentials(
            email=email,
            password=password,
        )
        credentials.validate()
        credential_line = b""
        credential_value = {}

        runner_command = state.get("runner_command")
        if not isinstance(runner_command, list) or not runner_command or not all(
            isinstance(item, str) and item for item in runner_command
        ):
            raise ControlError("runner command is invalid")
        max_bytes = int(state.get("log_max_bytes", DEFAULT_LOG_MAX_BYTES))
        backups = int(state.get("log_backups", DEFAULT_LOG_BACKUPS))
        logger = _configure_log(log_path, max_bytes, backups, run_id)
        _log_control_event(logger, "supervisor_starting", supervisor_pid=os.getpid())

        runner_environment = os.environ.copy()
        for name in (MASTER_KEY_ENV, "EMAIL", "PASSWORD"):
            runner_environment.pop(name, None)
        runner_options: dict[str, Any] = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "cwd": APP_DIR,
            "env": runner_environment,
            "text": True,
            "encoding": "utf-8",
            "errors": "backslashreplace",
            "bufsize": 1,
            "close_fds": True,
        }
        if os.name == "nt":
            runner_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            runner_options["start_new_session"] = True
        runner = subprocess.Popen(runner_command, **runner_options)
        assert runner.stdin is not None
        runner.stdin.write(
            json.dumps(credentials.as_dict(), ensure_ascii=False, separators=(",", ":"))
            + "\n"
        )
        runner.stdin.flush()
        runner.stdin.close()
        credentials = Credentials(email="", password="")

        _update_run_state(
            runtime_dir,
            run_id,
            status="running",
            supervisor_pid=os.getpid(),
            runner_pid=runner.pid,
            started_at=_utc_timestamp(),
        )
        _log_control_event(logger, "runner_started", runner_pid=runner.pid)

        output_queue: queue.Queue[str | None] = queue.Queue(maxsize=2048)

        def read_output() -> None:
            assert runner is not None and runner.stdout is not None
            try:
                for line in runner.stdout:
                    output_queue.put(line)
            finally:
                output_queue.put(None)

        reader = threading.Thread(target=read_output, name="super-run-output", daemon=True)
        reader.start()
        reader_finished = False

        while True:
            for _ in range(256):
                try:
                    line = output_queue.get_nowait()
                except queue.Empty:
                    break
                if line is None:
                    reader_finished = True
                    break
                logger.info(line.rstrip("\r\n"))

            current = _read_state(state_path)
            requested = bool(
                current.get("run_id") == run_id and current.get("stop_requested")
            ) or stop_event.is_set()
            if requested and not stop_requested:
                stop_requested = True
                stop_requested_at = time.monotonic()
                _update_run_state(runtime_dir, run_id, status="stopping")
                _log_control_event(logger, "runner_stop_requested", runner_pid=runner.pid)
                _request_process_stop(runner)

            if stop_requested and runner.poll() is None and stop_requested_at is not None:
                elapsed = time.monotonic() - stop_requested_at
                if elapsed >= STOP_GRACE_SECONDS and terminated_at is None:
                    terminated_at = time.monotonic()
                    _log_control_event(logger, "runner_terminate_requested", runner_pid=runner.pid)
                    _terminate_process(runner)
                elif terminated_at is not None and time.monotonic() - terminated_at >= TERMINATE_GRACE_SECONDS:
                    _log_control_event(logger, "runner_kill_requested", runner_pid=runner.pid)
                    _terminate_process(runner, force=True)
                    terminated_at = time.monotonic() + 3600

            return_code = runner.poll()
            if return_code is not None and (reader_finished or not reader.is_alive()):
                while True:
                    try:
                        line = output_queue.get_nowait()
                    except queue.Empty:
                        break
                    if line is not None:
                        logger.info(line.rstrip("\r\n"))
                break
            time.sleep(0.1)

        final_status = "stopped" if stop_requested else (
            "completed" if return_code == 0 else "failed"
        )
        _log_control_event(
            logger,
            "runner_exited",
            return_code=return_code,
            status=final_status,
        )
        _update_run_state(
            runtime_dir,
            run_id,
            status=final_status,
            return_code=return_code,
            stopped_at=_utc_timestamp(),
        )
        return 0 if final_status in {"stopped", "completed"} else 1
    except BaseException as exc:
        if runner is not None and runner.poll() is None:
            with contextlib.suppress(OSError):
                _terminate_process(runner)
        if logger is not None:
            _log_control_event(logger, "supervisor_failed", error=str(exc))
        with contextlib.suppress(Exception):
            _update_run_state(
                runtime_dir,
                run_id,
                status="failed",
                error=str(exc),
                stopped_at=_utc_timestamp(),
            )
        return 1
    finally:
        if logger is not None:
            for handler in list(logger.handlers):
                handler.close()
                logger.removeHandler(handler)


def end_background(
    *,
    runtime_dir: Path,
    timeout: float = STOP_GRACE_SECONDS + TERMINATE_GRACE_SECONDS + 5,
) -> dict[str, Any]:
    runtime_dir, state_path, _ = _runtime_paths(runtime_dir)
    _prepare_runtime_dir(runtime_dir)
    with _state_lock(runtime_dir):
        state = _read_state(state_path)
        if state.get("status") not in {"starting", "running", "stopping"}:
            return state
        if not _supervisor_alive(state):
            state.update(
                status="stale",
                error="recorded supervisor process is not running",
                stopped_at=_utc_timestamp(),
            )
            _atomic_write_json(state_path, state)
            return state
        state.update(
            status="stopping",
            stop_requested=True,
            stop_requested_at=_utc_timestamp(),
        )
        _atomic_write_json(state_path, state)
        run_id = state.get("run_id")

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        current = _read_state(state_path)
        if current.get("run_id") != run_id:
            raise ControlError("runtime state changed while stopping")
        if current.get("status") not in {"starting", "running", "stopping"}:
            return current
        if not _supervisor_alive(current):
            with _state_lock(runtime_dir):
                latest = _read_state(state_path)
                if latest.get("run_id") == run_id and latest.get("status") in {
                    "starting",
                    "running",
                    "stopping",
                }:
                    latest.update(
                        status="stale",
                        error="supervisor exited before finalizing state",
                        stopped_at=_utc_timestamp(),
                    )
                    _atomic_write_json(state_path, latest)
                return latest
        time.sleep(0.2)
    raise ControlError("background stop timed out; inspect state and log before retrying")


def background_status(runtime_dir: Path) -> dict[str, Any]:
    _, state_path, _ = _runtime_paths(runtime_dir)
    state = _read_state(state_path)
    if state.get("status") in {"starting", "running", "stopping"}:
        state = dict(state)
        state["process_alive"] = _supervisor_alive(state)
        if not state["process_alive"]:
            state["effective_status"] = "stale"
    return state


def _read_master_key_file(path: Path) -> str:
    path = path.expanduser().absolute()
    descriptor = -1
    try:
        flags = os.O_RDONLY
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(path, flags)
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ControlError(f"master key path is not a regular file: {path}")
        if metadata.st_size > MAX_MASTER_KEY_FILE_BYTES:
            raise ControlError(
                f"master key file exceeds {MAX_MASTER_KEY_FILE_BYTES} bytes: {path}"
            )
        if os.name != "nt":
            if metadata.st_mode & 0o177:
                raise ControlError(
                    f"master key file permissions must be 600 or stricter: {path}"
                )
            if hasattr(os, "geteuid") and metadata.st_uid != os.geteuid():
                raise ControlError(
                    f"master key file must be owned by the current user: {path}"
                )
        with os.fdopen(descriptor, "r", encoding="utf-8", newline="") as handle:
            descriptor = -1
            passphrase = handle.read().rstrip("\r\n")
    except (OSError, UnicodeError) as exc:
        raise ControlError(f"cannot read UTF-8 master key file: {path}") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if not passphrase:
        raise ControlError("master key file must not be empty")
    if "\n" in passphrase or "\r" in passphrase:
        raise ControlError("master key file must contain exactly one line")
    return passphrase


def _generate_master_key_file(path: Path) -> Path:
    path = path.expanduser().resolve()
    if path.exists():
        raise ControlError(f"master key file already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        descriptor = os.open(path, flags, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write((secrets.token_urlsafe(48) + "\n").encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        if os.name != "nt":
            path.chmod(0o600)
    except FileExistsError as exc:
        raise ControlError(f"master key file already exists: {path}") from exc
    except OSError as exc:
        raise ControlError(f"cannot create master key file: {path}") from exc
    return path


def _credentials_from_env_file(path: Path) -> Credentials:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise ControlError(f"dotenv file does not exist: {path}")
    try:
        values = dotenv_values(
            dotenv_path=path,
            encoding="utf-8",
            interpolate=False,
        )
    except (OSError, UnicodeError) as exc:
        raise ControlError(f"cannot read UTF-8 dotenv file: {path}") from exc
    email = values.get("EMAIL")
    password = values.get("PASSWORD")
    if not isinstance(email, str) or not isinstance(password, str):
        raise ControlError("dotenv file must define text EMAIL and PASSWORD values")
    credentials = Credentials(email=email, password=password)
    credentials.validate()
    return credentials


def _master_passphrase(*, confirm: bool, key_file: Path | None = None) -> str:
    from_environment = os.environ.pop(MASTER_KEY_ENV, None)
    if key_file is not None and from_environment is not None:
        raise ControlError(
            f"use either --master-key-file/{MASTER_KEY_FILE_ENV} or {MASTER_KEY_ENV}, not both"
        )
    if key_file is not None:
        return _read_master_key_file(key_file)
    if from_environment is not None:
        if not from_environment:
            raise ControlError(f"{MASTER_KEY_ENV} must not be empty")
        return from_environment
    passphrase = getpass.getpass("Master passphrase: ")
    if confirm:
        repeated = getpass.getpass("Confirm master passphrase: ")
        if passphrase != repeated:
            raise ControlError("master passphrases do not match")
    return passphrase


def _build_runner_command(args: argparse.Namespace) -> list[str]:
    command = [
        sys.executable,
        str(APP_DIR / "super_run.py"),
        "--live",
        "--credentials-stdin",
        "--max-batches",
        str(args.max_batches),
        "--batch-size",
        str(args.batch_size),
        "--concurrency",
        str(args.concurrency),
        "--batch-interval",
        str(args.batch_interval),
        "--auth-timeout",
        str(args.auth_timeout),
    ]
    if args.seed is not None:
        command.extend(("--seed", str(args.seed)))
    return command


def _validate_run_arguments(args: argparse.Namespace) -> None:
    if args.batch_size < 1:
        raise ControlError("batch size must be at least 1")
    if not 1 <= args.concurrency <= 10:
        raise ControlError("concurrency must be between 1 and 10")
    if args.max_batches < 0:
        raise ControlError("max batches must be zero or greater")
    if args.batch_interval < 0:
        raise ControlError("batch interval must be zero or greater")
    if args.auth_timeout <= 0:
        raise ControlError("authentication timeout must be greater than zero")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--run", action="store_true", help="decrypt credentials and start in background")
    action.add_argument("--end", action="store_true", help="gracefully stop the background process")
    action.add_argument("--status", action="store_true", help="show background process state")
    action.add_argument("--encrypt", action="store_true", help="interactively create an encrypted credential file")
    action.add_argument("--decrypt", action="store_true", help="verify and inspect an encrypted credential file")
    action.add_argument(
        "--generate-key",
        action="store_true",
        help="create a random owner-only master key file without printing it",
    )
    parser.add_argument(
        "--credential-file",
        type=Path,
        default=Path(os.getenv("SUPER_RUN_CREDENTIAL_FILE", DEFAULT_CREDENTIAL_FILE)),
        help=f"encrypted credential file (default: {DEFAULT_CREDENTIAL_FILE})",
    )
    parser.add_argument(
        "--runtime-dir",
        type=Path,
        default=Path(os.getenv("SUPER_RUN_RUNTIME_DIR", DEFAULT_RUNTIME_DIR)),
        help=f"state and log directory (default: {DEFAULT_RUNTIME_DIR})",
    )
    configured_key_file = os.getenv(MASTER_KEY_FILE_ENV)
    parser.add_argument(
        "--master-key-file",
        type=Path,
        default=Path(configured_key_file) if configured_key_file else None,
        help=f"UTF-8 master key file (or {MASTER_KEY_FILE_ENV}); POSIX mode must be 600 or stricter",
    )
    parser.add_argument(
        "--import-env",
        type=Path,
        help="read EMAIL and PASSWORD from a UTF-8 dotenv file during --encrypt",
    )
    parser.add_argument("--force", action="store_true", help="allow --encrypt to replace an existing credential file")
    parser.add_argument(
        "--show-password",
        action="store_true",
        help="allow --decrypt to print the plaintext password",
    )
    parser.add_argument("--batch-size", type=int, default=100, help="live payloads per batch")
    parser.add_argument("--concurrency", type=int, default=3, help="live request concurrency")
    parser.add_argument("--max-batches", type=int, default=0, help="zero means run continuously")
    parser.add_argument("--batch-interval", type=float, default=0.0, help="seconds between batches")
    parser.add_argument("--auth-timeout", type=float, default=30.0, help="authentication timeout seconds")
    parser.add_argument("--seed", type=int, default=None, help="optional deterministic random seed")
    return parser


def _internal_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--_supervise", action="store_true", required=True)
    parser.add_argument("--runtime-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if "--_supervise" in arguments:
        internal = _internal_parser().parse_args(arguments)
        return _supervise(internal.runtime_dir, internal.run_id)

    parser = build_parser()
    args = parser.parse_args(arguments)
    try:
        if args.force and not args.encrypt:
            raise ControlError("--force is only valid with --encrypt")
        if args.show_password and not args.decrypt:
            raise ControlError("--show-password is only valid with --decrypt")
        if args.import_env is not None and not args.encrypt:
            raise ControlError("--import-env is only valid with --encrypt")

        if args.generate_key:
            if args.master_key_file is None:
                raise ControlError("--generate-key requires --master-key-file")
            key_path = _generate_master_key_file(args.master_key_file)
            _emit("master_key_generated", path=str(key_path))
            return 0

        if args.encrypt:
            if args.import_env is not None:
                credentials = _credentials_from_env_file(args.import_env)
            else:
                credentials = Credentials(
                    email=input("BRAIN email: ").strip(),
                    password=getpass.getpass("BRAIN password: "),
                )
            passphrase = _master_passphrase(
                confirm=True,
                key_file=args.master_key_file,
            )
            write_credential_file(
                args.credential_file,
                credentials,
                passphrase,
                overwrite=args.force,
            )
            passphrase = ""
            credentials = Credentials(email="", password="")
            _emit("credentials_encrypted", path=str(args.credential_file.resolve()))
            return 0

        if args.decrypt:
            passphrase = _master_passphrase(
                confirm=False,
                key_file=args.master_key_file,
            )
            credentials = read_credential_file(args.credential_file, passphrase)
            passphrase = ""
            _emit(
                "credentials_decrypted",
                email=credentials.email,
                password=(
                    credentials.password
                    if args.show_password
                    else mask_password(credentials.password)
                ),
                password_visible=args.show_password,
            )
            return 0

        if args.run:
            _validate_run_arguments(args)
            passphrase = _master_passphrase(
                confirm=False,
                key_file=args.master_key_file,
            )
            credentials = read_credential_file(args.credential_file, passphrase)
            passphrase = ""
            state = start_background(
                credentials,
                runtime_dir=args.runtime_dir,
                runner_command=_build_runner_command(args),
            )
            credentials = Credentials(email="", password="")
            _emit(
                "background_started",
                supervisor_pid=state.get("supervisor_pid"),
                runner_pid=state.get("runner_pid"),
                log_file=state.get("log_file"),
            )
            return 0

        if args.end:
            state = end_background(runtime_dir=args.runtime_dir)
            _emit(
                "background_stopped",
                status=state.get("status"),
                return_code=state.get("return_code"),
            )
            return 0

        state = background_status(args.runtime_dir)
        _emit("background_status", **state)
        return 0 if state.get("status") == "running" and state.get("process_alive") else 3
    except (ControlError, CredentialStoreError, OSError, ValueError) as exc:
        print(
            json.dumps(
                {"event": "control_error", "error": str(exc)},
                ensure_ascii=False,
                sort_keys=True,
            ),
            file=sys.stderr,
            flush=True,
        )
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
