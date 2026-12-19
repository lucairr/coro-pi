"""Private, local artwork. Only exact published pack digests are accepted."""
import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from room import check

PACK_SHA256 = "52dd13209d6b8dc5bc9176189c73811b0609b0ef9e7d3ef182fdb9ca3794ad42"
LIMIT = 1024 * 1024


class Party:
    def __init__(self, directory: Path):
        self.path = directory / "natale.zip"
        self.images = {}
        if self.path.is_file() and self.path.stat().st_size <= LIMIT:
            payload = self.path.read_bytes()
            if hashlib.sha256(payload).hexdigest() == PACK_SHA256:
                self.images = self.decode(payload)

    @staticmethod
    def decode(payload):
        check(len(payload) <= LIMIT and hashlib.sha256(payload).hexdigest() == PACK_SHA256,
              "Seleziona lo ZIP originale Cena di Natale 2026, senza estrarlo.")
        # Verify the exact pack before parsing. Never extract paths to the Pi.
        with ZipFile(BytesIO(payload)) as archive:
            return {"scene": (archive.read("palco.webp"), "image/webp"),
                    "cast": (archive.read("locandina.jpg"), "image/jpeg")}

    def install(self, payload):
        images = self.decode(payload)
        temp = self.path.with_suffix(".tmp")
        temp.write_bytes(payload)
        temp.chmod(0o600)
        temp.replace(self.path)
        self.images = images

    def forget(self):
        self.path.unlink(missing_ok=True)
        self.images.clear()
