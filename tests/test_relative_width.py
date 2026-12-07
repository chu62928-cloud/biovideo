import numpy as np
import pytest
from PIL import Image

from biology_expert.relative_width import contract_error, edge_width
from biology_expert.product_v6 import _repaired_check


def test_pixel_edge_refinement():
    pixels = np.full((80, 400, 3), 160, dtype=np.uint8)
    pixels[:, 155:245] = 5
    image = Image.fromarray(pixels)
    assert edge_width(image, [390, 609, 500]) == 90
    with pytest.raises(ValueError, match="edge not resolved"):
        edge_width(image, [200, 750, 500])


def test_contract_and_repair_check():
    rule = dict(subject="opening", reference="outer ring", direction="increase", start=0, end=3)
    assert contract_error(rule, 5) is None
    assert contract_error(rule | {"end": 6}, 5)
    assert contract_error(rule | {"direction": "open"}, 5)
    assert contract_error(rule | {"subject": "Outer ring "}, 5)
    assert _repaired_check("MOTION", {"checks": {"relative_width": False}}) == "relative_width"
