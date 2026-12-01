import numpy as np

from app.services.quality import assess


def test_scores_are_in_range(clean_image):
    scores = assess(clean_image)
    for key in ("score", "sharpness", "contrast", "noise", "exposure"):
        assert 0.0 <= scores[key] <= 100.0, (key, scores[key])


def test_flat_image_scores_lower_than_textured(clean_image):
    flat = np.full_like(clean_image, 128)
    flat_scores = assess(flat)
    textured_scores = assess(clean_image)

    assert flat_scores["contrast"] < textured_scores["contrast"]
    assert flat_scores["score"] < textured_scores["score"]


def test_noise_penalty(clean_image):
    rng = np.random.default_rng(3)
    noisy = np.clip(clean_image.astype(np.int16) + rng.integers(-45, 46, clean_image.shape), 0, 255).astype(
        np.uint8
    )

    assert assess(noisy)["noise"] < assess(clean_image)["noise"]


def test_grayscale_input_is_supported(clean_image):
    gray = clean_image[..., 0] * 0.299 + clean_image[..., 1] * 0.587 + clean_image[..., 2] * 0.114
    scores = assess(gray.astype(np.uint8))
    assert 0.0 <= scores["score"] <= 100.0
