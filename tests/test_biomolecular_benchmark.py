"""Ensure benchmark image/camera checks reject misleading output."""

import hashlib
import importlib.util
from pathlib import Path
import struct
import zlib

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "biomolecular_runner", ROOT / "benchmarks/biomolecular/run.py"
)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def png(pixels):
    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00" + pixels))
        + chunk(b"IEND", b"")
    )


def test_retrieved_png_has_expected_pixels():
    pixels = bytes([255, 0, 0, 255, 0, 0, 0, 0])
    result = runner.validate_png(png(pixels), [2, 1])
    assert result["nontransparent_pixels"] == 1
    assert result["pixel_sha256"] == hashlib.sha256(pixels).hexdigest()


@pytest.mark.parametrize("pixels", [bytes(8), bytes([255] * 8)])
def test_empty_or_opaque_background_is_not_a_valid_fixture_render(pixels):
    with pytest.raises(AssertionError):
        runner.validate_png(png(pixels), [2, 1])


def test_wrong_resolution_is_rejected():
    with pytest.raises(AssertionError):
        runner.validate_png(png(bytes([255, 0, 0, 255, 0, 0, 0, 0])), [512, 512])
