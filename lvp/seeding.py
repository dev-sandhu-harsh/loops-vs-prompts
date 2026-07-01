import hashlib


_MASK = (1 << 31) - 1


def derive_seed(*parts):
    """Deterministic per-call seed in [0, 2^31). Stable across processes, unlike hash()."""
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(digest[:8], 16) & _MASK
