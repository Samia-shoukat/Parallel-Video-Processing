"""Parallel performance formulas."""


def speedup(sequential_time: float, parallel_time: float) -> float:
    """S = T_sequential / T_parallel"""
    if sequential_time <= 0 or parallel_time <= 0:
        raise ValueError("Execution times must be positive.")
    return sequential_time / parallel_time


def efficiency(speedup_value: float, workers: int) -> float:
    """E = S / p"""
    if workers < 1:
        raise ValueError("Workers must be at least 1.")
    return speedup_value / workers


def amdahl_speedup(serial_fraction: float, workers: int) -> float:
    """Amdahl's Law: S(p) = 1 / (f + (1 - f) / p)"""
    if not 0 <= serial_fraction <= 1:
        raise ValueError("The serial fraction must be between 0 and 1.")
    return 1 / (serial_fraction + (1 - serial_fraction) / workers)


def karp_flatt(speedup_value: float, workers: int):
    """Experimentally determined serial fraction: e = (1/S - 1/p) / (1 - 1/p).

    It contains both the truly serial work and the parallel overhead. It can
    exceed 1 when a parallel run is slower than the sequential one. Undefined
    for a single worker.
    """
    if workers < 2:
        return None
    return (1 / speedup_value - 1 / workers) / (1 - 1 / workers)
