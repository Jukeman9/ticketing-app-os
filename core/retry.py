# core/retry.py
import time
import functools
from typing import Callable, Any, Tuple, Type


def retry_on_exception(
    max_retries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,)
):
    """
    Decorator to retry function calls on specific exceptions.
    
    Args:
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries in seconds
        backoff: Multiplier for delay after each retry
        exceptions: Tuple of exception types to retry on
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt == max_retries:
                        break
                    
                    print(f"[retry] Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {e}")
                    time.sleep(current_delay)
                    current_delay *= backoff
            
            # Re-raise the last exception if all retries failed
            raise last_exception
        
        return wrapper
    return decorator


def circuit_breaker(failure_threshold: int = 5, reset_timeout: float = 60.0):
    """
    Simple circuit breaker pattern implementation.
    
    Args:
        failure_threshold: Number of failures before opening circuit
        reset_timeout: Time to wait before attempting to close circuit
    """
    def decorator(func: Callable) -> Callable:
        # State tracking
        func._failures = 0
        func._last_failure_time = 0
        func._state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
        
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            current_time = time.time()
            
            # Check if we should attempt to close the circuit
            if func._state == "OPEN":
                if current_time - func._last_failure_time > reset_timeout:
                    func._state = "HALF_OPEN"
                    print(f"[circuit] Attempting to close circuit for {func.__name__}")
                else:
                    raise Exception(f"Circuit breaker OPEN for {func.__name__}")
            
            try:
                result = func(*args, **kwargs)
                
                # Success - reset failure count and close circuit
                if func._state == "HALF_OPEN":
                    func._state = "CLOSED"
                    print(f"[circuit] Circuit CLOSED for {func.__name__}")
                
                func._failures = 0
                return result
                
            except Exception as e:
                func._failures += 1
                func._last_failure_time = current_time
                
                if func._failures >= failure_threshold:
                    func._state = "OPEN"
                    print(f"[circuit] Circuit OPEN for {func.__name__} after {func._failures} failures")
                
                raise e
        
        return wrapper
    return decorator