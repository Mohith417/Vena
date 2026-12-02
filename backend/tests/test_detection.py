import numpy as np

from app.services.detection import HeuristicDetector


def recall_inside(prediction: np.ndarray, truth: np.ndarray) -> float:
    truth = truth > 0
    if not truth.any():
        return 1.0
    return float((prediction[truth] > 0).mean())


def test_detects_obvious_damage(sample):
    result = HeuristicDetector(0.5).detect(sample.damaged)

    assert result.backend == "heuristic"
    assert result.mask.shape == sample.damaged.shape[:2]
    assert result.mask.dtype == np.uint8
    assert set(np.unique(result.mask)).issubset({0, 255})
    assert 0.0 < result.damage_ratio < 0.6
    # Most of the painted damage must be found.
    assert recall_inside(result.mask, sample.mask) > 0.5


def test_clean_image_has_little_damage(clean_image):
    result = HeuristicDetector(0.2).detect(clean_image)
    assert result.damage_ratio < 0.1


def test_higher_sensitivity_marks_at_least_as_much(sample):
    low = HeuristicDetector(0.0).detect(sample.damaged)
    high = HeuristicDetector(1.0).detect(sample.damaged)
    assert high.damage_ratio >= low.damage_ratio


def test_flat_torn_patch_is_detected(clean_image):
    """A white tear on a photo is flat, bright and sharply discontinuous."""
    damaged = clean_image.copy()
    damaged[80:130, 150:210] = 250

    result = HeuristicDetector(0.5).detect(damaged)
    patch = result.mask[80:130, 150:210]
    assert float((patch > 0).mean()) > 0.8


def test_flat_bright_field_is_not_damage():
    """A plain, evenly lit bright field must not be treated as a hole."""
    field = np.full((200, 300, 3), 238, dtype=np.uint8)
    result = HeuristicDetector(0.5).detect(field)
    assert result.damage_ratio < 0.01
