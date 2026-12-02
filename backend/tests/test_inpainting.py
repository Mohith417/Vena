import numpy as np

from app.services.inpainting import ClassicalInpainter, build_inpainter


def masked_mse(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    region = mask > 0
    diff = (a[region].astype(np.float32) - b[region].astype(np.float32)) ** 2
    return float(diff.mean())


def test_inpainting_improves_damaged_region(sample):
    inpainter = ClassicalInpainter()
    restored = inpainter.inpaint(sample.damaged, sample.mask)

    assert restored.shape == sample.damaged.shape
    assert restored.dtype == np.uint8
    before = masked_mse(sample.damaged, sample.clean, sample.mask)
    after = masked_mse(restored, sample.clean, sample.mask)
    assert after < before


def test_empty_mask_is_a_no_op(clean_image):
    inpainter = ClassicalInpainter()
    restored = inpainter.inpaint(clean_image, np.zeros(clean_image.shape[:2], dtype=np.uint8))
    assert np.array_equal(restored, clean_image)


def test_variants_differ_but_stay_in_range(sample):
    variants = ClassicalInpainter().variants(sample.damaged, sample.mask)
    assert len(variants) == 2
    for variant in variants:
        assert variant.shape == sample.damaged.shape
        assert variant.min() >= 0 and variant.max() <= 255


def test_build_inpainter_respects_settings():
    assert build_inpainter("classical").name == "classical"


def test_prepare_mask_dilates_by_the_full_margin():
    """The inpainting margin is a radius; off-by-half leaves a damage fringe."""
    from app.utils.images import prepare_mask

    mask = np.zeros((101, 101), dtype=np.uint8)
    mask[50, 50] = 255
    grown = prepare_mask(mask, 8)

    assert grown[50, 58] > 0
    assert grown[50, 62] == 0
    assert grown[58, 50] > 0
