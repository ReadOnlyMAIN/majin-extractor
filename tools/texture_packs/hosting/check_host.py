"""Probe the unlisted Worker routes without printing their URLs."""
import argparse
import hashlib
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from prepare import AUDIO, HOST, PACKS, VOICES


def check(origin, access_only=False):
    catalog = json.loads((HOST / "catalog.json").read_text())

    def request(path, status, headers=None, method="GET"):
        try:
            response = urlopen(Request(origin + path, headers={"User-Agent": "MajinPackValidator/1.0", **(headers or {})}, method=method), timeout=90)
        except HTTPError as error:
            response = error
        with response:
            assert response.status == status, (status, response.status)
            assert "noindex" in response.headers.get("X-Robots-Tag", "")
            return response.headers, response.read()

    request("/", 404)
    request("/catalog.json", 404)
    request("/2-0.bin", 404)
    assert b"Disallow: /" in request("/robots.txt", 200)[1]
    for pack in catalog["packs"]:
        path = pack["path"]
        size = pack["size"]
        level = pack["scale"]
        request(path, 404)
        request(path, 416, {"X-Majin-Pack":"1", "Range":"bytes=1-2"})
        cors, _ = request(path, 204, {"Origin":"https://example.org",
                                     "Access-Control-Request-Method":"GET",
                                     "Access-Control-Request-Headers":"x-majin-pack,range"}, "OPTIONS")
        assert "x-majin-pack" in cors["Access-Control-Allow-Headers"].lower()
        print(level, "unlisted access and CORS verified", flush=True)
        if access_only:
            continue
        digest = hashlib.sha256()
        for start in range(0, size, catalog["chunk"]):
            end = min(start + catalog["chunk"], size) - 1
            headers, data = request(path, 206, {"X-Majin-Pack":"1", "Range":f"bytes={start}-{end}"})
            assert headers["Content-Range"] == f"bytes {start}-{end}/{size}"
            assert len(data) == end-start+1
            digest.update(data)
        if level in VOICES:
            expected = hashlib.sha256((AUDIO / f"{VOICES[level]}.pck").read_bytes()).hexdigest()
        else:
            expected = (PACKS / f"map513-x{level}.pck.sha256").read_text().split()[0]
        assert digest.hexdigest() == expected
        print(level, size, "verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--access-only", action="store_true")
    args = parser.parse_args()
    check(args.origin.rstrip("/"), args.access_only)
