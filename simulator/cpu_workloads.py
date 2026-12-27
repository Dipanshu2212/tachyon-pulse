"""CPU-intensive work for the local simulator."""
import hashlib


def hash_workload(iterations: int = 10_000) -> str:
    """Run a deterministic sequence of hashes on the calling thread."""
    data = b"tachyon-pulse"
    for _ in range(iterations):
        data = hashlib.sha256(data).hexdigest().encode()
    return data.decode()[:20]
