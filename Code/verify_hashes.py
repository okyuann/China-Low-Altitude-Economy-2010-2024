from hashlib import sha256
from pathlib import Path

root = Path(__file__).resolve().parents[1]
expected = (root / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
for row in expected:
    digest, name = row.split("  ", 1)
    path = (root / name).resolve()
    if not path.is_relative_to(root) or sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"Hash mismatch: {name}")
print(f"Verified {len(expected)} files.")
