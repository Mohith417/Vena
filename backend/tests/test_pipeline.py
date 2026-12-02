import numpy as np

from app.services.confidence import build_confidence, summarise
from app.services.pipeline import run_pipeline


def test_pipeline_produces_all_outputs(sample):
    stages: list[str] = []
    output = run_pipeline(
        sample.damaged,
        provided_mask=sample.mask,
        report=lambda stage, progress: stages.append(stage),
    )

    height, width = sample.damaged.shape[:2]
    for array in (
        output.original,
        output.mask,
        output.overlay,
        output.restored,
        output.confidence,
        output.heatmap,
        output.difference,
    ):
        assert array.shape[:2] == (height, width)

    assert output.confidence.shape == (height, width)
    assert output.damaged_pixels > 0
    assert output.restored_pixels > 0
    assert output.detection.backend == "manual"
    assert output.inpaint_backend == "classical"
    assert 0.0 <= output.confidence_summary["mean_confidence"] <= 100.0
    assert output.quality_after["score"] >= 0.0
    assert output.elapsed_seconds >= 0.0
    assert stages[-1] == "Done"


def test_pipeline_detects_damage_when_no_mask_given(sample):
    output = run_pipeline(sample.damaged)
    assert output.detection.backend == "heuristic"
    assert output.damaged_pixels > 0
    assert output.notes == []


def test_clean_image_gets_full_confidence(clean_image):
    output = run_pipeline(clean_image, provided_mask=np.zeros(clean_image.shape[:2], np.uint8))
    assert np.all(output.confidence == 255)
    assert output.confidence_summary["mean_confidence"] == 100.0
    assert output.restored_pixels == 0
    assert output.notes


def test_confidence_drops_inside_large_holes():
    mask = np.zeros((128, 128), dtype=np.uint8)
    mask[20:108, 20:108] = 255
    variants = [np.full((128, 128, 3), 100, np.uint8), np.full((128, 128, 3), 160, np.uint8)]

    confidence = build_confidence(mask, variants, (128, 128))
    summary = summarise(confidence, mask)

    assert confidence[0, 0] == 255  # undamaged corner stays certain
    assert confidence[64, 64] < 128  # centre of the hole is uncertain
    assert summary["mean_confidence"] < 100.0
    assert summary["low_confidence_percent"] > 0.0


def test_pipeline_crops_padded_inpainter_output(monkeypatch):
    """LaMa pads to a multiple of 8; outputs must still match the input size."""
    import app.services.pipeline as pipeline_module

    image = np.full((61, 83, 3), 120, np.uint8)
    mask = np.zeros((61, 83), np.uint8)
    mask[10:30, 10:40] = 255

    class PaddedInpainter:
        name = "padded"

        def variants(self, img, msk):
            height, width = img.shape[:2]
            big = np.full((height + 7, width + 5, 3), 90, np.uint8)
            return [big, big]

    monkeypatch.setattr(pipeline_module, "build_inpainter", lambda backend: PaddedInpainter())
    output = pipeline_module.run_pipeline(image, provided_mask=mask)

    assert output.restored.shape == image.shape
    assert output.confidence.shape == (61, 83)
    assert output.difference.shape[:2] == (61, 83)
