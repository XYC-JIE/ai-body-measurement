import hashlib


def image_seed(*chunks: bytes) -> int:
    digest = hashlib.sha256()
    for chunk in chunks:
        digest.update(chunk)
    return int.from_bytes(digest.digest()[:8], "big", signed=False)
