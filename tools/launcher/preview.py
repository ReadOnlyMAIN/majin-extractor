"""Small texture thumbnails that help to recognise a resource before exporting it."""

import struct

from PIL import Image
from PySide6.QtCore import QObject, QRunnable, Signal
from PySide6.QtGui import QImage

from ..conversion import xet_to_png as xet
from ..extraction.pak_extractor import indexed_resources

LIMIT = 6
SIZE = 128


def decode_thumbnail(data: bytes) -> Image.Image | None:
    """Decode a small mip level of an XET texture."""
    if data[:4] != xet.MAGIC or len(data) < 0x84:
        return None
    width, height = struct.unpack_from(">HH", data, 0x80)
    if min(width, height) < 16:
        return None
    offset, kind = xet.find_offset_and_format(data, width, height)
    size_of = xet.dxt5_size if kind == "DXT5" else xet.dxt1_size
    payload = data[offset:]
    color_first = kind == "DXT5" and xet.dxt5_color_first(payload)
    while max(width, height) > 2 * SIZE:
        skip = size_of(width, height)
        half = max(1, width // 2), max(1, height // 2)
        if len(payload) < skip + size_of(*half):
            break
        payload, (width, height) = payload[skip:], half
    payload = payload[:size_of(width, height)]
    pixels = (xet.decode_dxt5_xet(payload, width, height, color_first=color_first)
              if kind == "DXT5" else xet.decode_dxt1(payload, width, height))
    image = Image.frombytes("RGBA", (width, height), pixels)
    image.thumbnail((SIZE, SIZE))
    return image


def thumbnails(resource) -> list[tuple[str, Image.Image]]:
    found = []
    for archive in resource.paks:
        textures = [(name, data) for name, _, data in indexed_resources(archive.read_bytes())
                    if data[:4] == xet.MAGIC]
        # Color maps are the most recognisable textures.
        textures.sort(key=lambda item: ("_c" not in item[0].rsplit("/", 1)[-1], item[0]))
        for name, data in textures:
            image = decode_thumbnail(data)
            if image:
                found.append((name.rsplit("/", 1)[-1], image))
            if len(found) == LIMIT:
                return found
    return found


class PreviewSignals(QObject):
    ready = Signal(str, list)  # resource id, [(name, QImage)]


class PreviewTask(QRunnable):
    def __init__(self, resource, signals):
        super().__init__()
        self.resource, self.signals = resource, signals

    def run(self):
        try:
            images = [
                (name, QImage(image.tobytes(), image.width, image.height, 4 * image.width,
                              QImage.Format_RGBA8888).copy())
                for name, image in thumbnails(self.resource)
            ]
        except Exception:  # a preview must never block an export
            images = []
        self.signals.ready.emit(self.resource.id, images)
