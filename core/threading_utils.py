# core/threading_utils.py
import threading
import functools
from typing import Callable, Any
from core.logger import get_logger


logger = get_logger("ticketing.threading")


def safe_thread(func: Callable) -> Callable:
    """
    Decorator to wrap thread functions with proper error handling.
    
    Args:
        func: Function to be executed in thread
        
    Returns:
        Wrapped function with error handling
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs) -> Any:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Thread {threading.current_thread().name} failed: {e}", exc_info=True)
            # Don't re-raise in daemon threads to prevent silent failures
            return None
    
    return wrapper


def start_daemon_thread(target: Callable, args: tuple = (), name: str = None) -> threading.Thread:
    """
    Start a daemon thread with proper error handling.
    
    Args:
        target: Function to execute in thread
        args: Arguments to pass to function
        name: Thread name for logging
        
    Returns:
        Started thread object
    """
    # Wrap target with error handling
    safe_target = safe_thread(target)
    
    # Create and start thread
    thread = threading.Thread(
        target=safe_target,
        args=args,
        name=name or f"daemon-{threading.active_count()}",
        daemon=True
    )
    
    logger.debug(f"Starting daemon thread: {thread.name}")
    thread.start()
    
    return thread


class ThreadSafeCounter:
    """Thread-safe counter for tracking operations."""
    
    def __init__(self, initial_value: int = 0):
        self._value = initial_value
        self._lock = threading.Lock()
    
    def increment(self) -> int:
        """Increment counter and return new value."""
        with self._lock:
            self._value += 1
            return self._value
    
    def decrement(self) -> int:
        """Decrement counter and return new value."""
        with self._lock:
            self._value -= 1
            return self._value
    
    @property
    def value(self) -> int:
        """Get current counter value."""
        with self._lock:
            return self._value