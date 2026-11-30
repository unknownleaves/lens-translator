import unittest
from threading import Event
from urllib.error import HTTPError
from retry import translate_with_retry

class FastStop(Event):
    def wait(self, timeout=None):
        return self.is_set()

class RetryTests(unittest.TestCase):
    def test_retries_before_success(self):
        attempts = []
        def operation(n):
            attempts.append(n)
            if n < 3:
                raise ValueError("Invalid model response")
            return {"translation": "Hello"}
        result = translate_with_retry(operation, FastStop(), lambda *args: None)
        self.assertEqual(attempts, [1, 2, 3])
        self.assertEqual(result["translation"], "Hello")
        self.assertEqual(result["attempts"], 3)
        self.assertEqual(len(result["retry_errors"]), 2)
    def test_exhaustion(self):
        def operation(n):
            raise TimeoutError("timeout")
        result = translate_with_retry(operation, FastStop(), lambda *args: None)
        self.assertEqual(result["attempts"], 3)
        self.assertEqual(result["error"], "timeout")
    def test_permanent_error(self):
        def operation(n):
            raise FileNotFoundError("missing")
        result = translate_with_retry(operation, FastStop(), lambda *args: None)
        self.assertEqual(result["attempts"], 1)
    def test_cancel_before_retry(self):
        stop = FastStop()
        def operation(n):
            stop.set()
            raise TimeoutError("timeout")
        self.assertIsNone(translate_with_retry(operation, stop, lambda *args: None))
