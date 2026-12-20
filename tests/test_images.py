"""Test image loading, including truncated images."""

import io
import subprocess
import sys

import pytest
from PIL import Image, ImageFile

from weasyprint import DEFAULT_OPTIONS
from weasyprint.images import get_image_from_uri
from weasyprint.urls import URLFetcherResponse


@pytest.mark.parametrize('preset', [False, True])
def test_import_does_not_change_load_truncated_images(preset):
    code = (
        'from PIL import ImageFile\n'
        f'ImageFile.LOAD_TRUNCATED_IMAGES = {preset}\n'
        'import weasyprint.images\n'
        f'assert ImageFile.LOAD_TRUNCATED_IMAGES is {preset}\n')
    subprocess.run([sys.executable, '-c', code], check=True)


def truncated_image_data(image_format, mode):
    pillow_image = Image.new(mode, (128, 128))
    pillow_image.putdata([
        tuple((x * 7 + y * 13 + i * 31) % 256 for i in range(len(mode)))
        for y in range(128) for x in range(128)])
    buffer = io.BytesIO()
    pillow_image.save(buffer, format=image_format)
    data = buffer.getvalue()
    # Keep the header but cut the image data short.
    return data[:int(len(data) * (0.7 if image_format == 'JPEG' else 0.8))]


@pytest.mark.parametrize(('image_format', 'mode', 'dpi_ratio', 'optimize'), [
    # Decoded while re-encoding in RasterImage.
    ('JPEG', 'RGB', 1, True),
    # Decoded while generating a thumbnail from the original data.
    ('JPEG', 'RGB', 0.5, False),
    # Decoded while extracting the alpha channel from the original data.
    ('PNG', 'RGBA', 1, False),
    # Decoded while extracting PNG data from the original data.
    ('PNG', 'RGB', 1, False),
])
def test_truncated_image_still_loads(
        monkeypatch, image_format, mode, dpi_ratio, optimize):
    monkeypatch.setattr(ImageFile, 'LOAD_TRUNCATED_IMAGES', False)
    data = truncated_image_data(image_format, mode)
    # The fixture really is truncated for plain Pillow.
    with pytest.raises(OSError, match='truncated'):
        Image.open(io.BytesIO(data)).load()

    def url_fetcher(url):
        return URLFetcherResponse(
            url, data, {'Content-Type': f'image/{image_format.lower()}'})

    options = dict(DEFAULT_OPTIONS, optimize_images=optimize)
    image = get_image_from_uri(
        {}, url_fetcher, options, f'https://example.com/image.{image_format}')
    assert image is not None
    assert (image.width, image.height) == (128, 128)
    assert ImageFile.LOAD_TRUNCATED_IMAGES is False

    assert image.get_x_object(True, dpi_ratio) is not None
    assert ImageFile.LOAD_TRUNCATED_IMAGES is False
