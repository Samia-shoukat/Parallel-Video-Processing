"""The five image-processing operations.

Every operation works on ONE frame and needs nothing from other frames, so the
problem is "embarrassingly parallel": frames can be processed in any order on
any worker, as long as they are written back in the original order.
"""
from dataclasses import dataclass

import cv2
import numpy as np

# Operations are always applied in this order, whatever order the user picked,
# so that all execution modes produce the same picture.
OPERATIONS = ("resize", "brightness", "grayscale", "blur", "edges")
LABELS = {
    "resize": "Video Resizing",
    "brightness": "Brightness Adjustment",
    "grayscale": "Grayscale Conversion",
    "blur": "Gaussian Blur",
    "edges": "Edge Detection (Canny)",
}


@dataclass(frozen=True)
class FilterSettings:
    operations: tuple = ("grayscale",)
    scale: float = 0.5
    brightness: int = 30
    blur_kernel: int = 9
    canny_low: int = 80
    canny_high: int = 160

    def __post_init__(self):
        unknown = set(self.operations) - set(OPERATIONS)
        if unknown:
            raise ValueError(f"Unknown operation(s): {', '.join(sorted(unknown))}")
        if not self.operations:
            raise ValueError("Select at least one processing operation.")
        if not 0.1 <= self.scale <= 2.0:
            raise ValueError("Resize scale must be between 0.1 and 2.0.")
        if not -255 <= self.brightness <= 255:
            raise ValueError("Brightness must be between -255 and 255.")
        if self.blur_kernel < 1 or self.blur_kernel % 2 == 0:
            raise ValueError("Blur kernel size must be a positive odd number.")
        if not 0 <= self.canny_low <= self.canny_high:
            raise ValueError("Canny thresholds must satisfy 0 <= low <= high.")

    def describe(self) -> str:
        return ", ".join(LABELS[op] for op in OPERATIONS if op in self.operations)


def output_size(width: int, height: int, settings: FilterSettings) -> tuple:
    """(width, height) of processed frames. H.264 (yuv420p) needs even sizes."""
    if "resize" in settings.operations:
        width = max(2, round(width * settings.scale))
        height = max(2, round(height * settings.scale))
    return width + width % 2, height + height % 2


def apply_filters(frame: np.ndarray, settings: FilterSettings) -> np.ndarray:
    """Apply the selected operations to a BGR frame and return a BGR frame."""
    ops = settings.operations
    height, width = frame.shape[:2]
    target_w, target_h = output_size(width, height, settings)

    if "resize" in ops:
        interpolation = cv2.INTER_AREA if settings.scale < 1 else cv2.INTER_LINEAR
        frame = cv2.resize(frame, (target_w, target_h), interpolation=interpolation)
    if "brightness" in ops:
        # add/subtract saturate at 0 and 255 instead of wrapping around
        offset = np.full_like(frame, abs(settings.brightness))
        frame = (cv2.add if settings.brightness >= 0 else cv2.subtract)(frame, offset)
    if "grayscale" in ops:
        frame = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    if "blur" in ops:
        frame = cv2.GaussianBlur(frame, (settings.blur_kernel, settings.blur_kernel), 0)
    if "edges" in ops:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, settings.canny_low, settings.canny_high)
        frame = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)

    if (frame.shape[1], frame.shape[0]) != (target_w, target_h):
        # Odd-sized source without resizing: repeat the last row/column once.
        frame = cv2.copyMakeBorder(frame, 0, target_h - frame.shape[0], 0,
                                   target_w - frame.shape[1], cv2.BORDER_REPLICATE)
    return frame
