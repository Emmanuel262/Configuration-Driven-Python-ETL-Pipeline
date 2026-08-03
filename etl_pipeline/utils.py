"""
Utility functions: retry decorator, logging setup, etc.
"""

import time
import logging
from functools import wraps
from typing import Callable

log = logging.getLogger(__name__)


def retry_on_exception(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """
    Retry decorator with exponential backoff.
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            retries = 0
            current_delay = delay
            while retries < max_retries:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    retries += 1
                    if retries >= max_retries:
                        log.error(f"Retry exhausted for {func.__name__}: {str(e)}")
                        raise
                    log.warning(f"Retry {retries}/{max_retries} for {func.__name__} after error: {str(e)}")
                    time.sleep(current_delay)
                    current_delay *= backoff
            return None  # unreachable

        return wrapper

    return decorator


def setup_logging(level=logging.INFO):
    """Configure logging with a standard format."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
