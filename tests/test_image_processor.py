import numpy as np

from src.vision.image_processor import ImageProcessor
from src.utils.helpers import calculate_iou


def test_resize_with_aspect():
    img = np.zeros((100, 200, 3), dtype=np.uint8)
    proc = ImageProcessor(debug=False)
    resized, scale = proc.resize_with_aspect(img, (200, 200))
    assert resized.shape == (200, 200, 3)
    assert 0 < scale <= 2.0


def test_extract_roi():
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    proc = ImageProcessor(debug=False)
    roi = proc.extract_roi(img, (10, 10, 30, 30), padding=5)
    assert roi.shape[0] > 0 and roi.shape[1] > 0


def test_iou_basic():
    box1 = (0, 0, 10, 10)
    box2 = (5, 5, 15, 15)
    iou = calculate_iou(box1, box2)
    assert 0 < iou < 1
