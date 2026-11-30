"""Bounded per-image retries, independent of UI and inference engine."""
from urllib.error import HTTPError, URLError

def retryable(exc):
    if isinstance(exc, HTTPError):
        return exc.code in (408, 429, 500, 502, 503, 504)
    if isinstance(exc, (FileNotFoundError, PermissionError)):
        return False
    if isinstance(exc, ValueError):
        return not str(exc).startswith(("Unsupported local model", "Image exceeds"))
    return isinstance(exc, (URLError, TimeoutError, ConnectionError, RuntimeError))

def translate_with_retry(operation, stop, notify, max_attempts=3):
    errors = []
    for attempt in range(1, max_attempts + 1):
        if stop.is_set():
            return None
        notify(attempt, max_attempts, errors[-1] if errors else "")
        try:
            result = operation(attempt)
            return {**result, "attempts": attempt, "retry_errors": errors}
        except Exception as exc:
            errors.append(str(exc))
            if attempt == max_attempts or not retryable(exc):
                return {"error": str(exc), "attempts": attempt, "retry_errors": errors}
            if stop.wait(min(2 ** attempt, 8)):
                return None
    return None
