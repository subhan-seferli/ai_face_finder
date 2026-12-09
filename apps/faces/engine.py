"""Üz tanıma mühərriki (InsightFace buffalo_l, CPU).

Model ilk istifadədə internetdən yüklənir (~280 MB) və
C:\\Users\\<ad>\\.insightface\\models qovluğunda saxlanır.
"""
import io
import threading
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MIN_DET_SCORE = 0.5
MAX_SIDE = 1600

_lock = threading.Lock()
_app = None


class EngineUnavailable(Exception):
    """insightface qurulmayıb və ya model yüklənə bilmədi."""


@dataclass
class DetectedFace:
    embedding: list
    det_score: float
    area: float


def _get_app():
    global _app
    if _app is None:
        with _lock:
            if _app is None:
                try:
                    from insightface.app import FaceAnalysis
                except ImportError as exc:
                    raise EngineUnavailable(
                        "insightface qurulmayıb (pip install insightface onnxruntime opencv-python-headless)"
                    ) from exc
                app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
                app.prepare(ctx_id=-1, det_size=(640, 640))
                _app = app
    return _app


def warmup():
    """Modeli əvvəlcədən yükləyir (ilk dəfə yükləmə uzun çəkə bilər)."""
    _get_app()


def _load_image(data: bytes) -> np.ndarray:
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("Şəkil oxuna bilmədi.") from exc
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return np.asarray(img)[:, :, ::-1].copy()  # RGB -> BGR


def analyze(data: bytes) -> list:
    """Şəkildəki üzləri qaytarır (böyükdən kiçiyə). Üz yoxdursa boş siyahı."""
    arr = _load_image(data)
    app = _get_app()
    result = []
    for f in app.get(arr):
        score = float(f.det_score)
        if score < MIN_DET_SCORE:
            continue
        x1, y1, x2, y2 = (float(v) for v in f.bbox)
        result.append(
            DetectedFace(
                embedding=[float(v) for v in f.normed_embedding],
                det_score=score,
                area=max(0.0, x2 - x1) * max(0.0, y2 - y1),
            )
        )
    result.sort(key=lambda d: d.area, reverse=True)
    return result
