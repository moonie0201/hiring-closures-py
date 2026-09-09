"""The sdist must ship the test suite byte-for-byte, so downstream can run `pytest` from it."""

import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_sdist_includes_conftest_and_all_test_modules(tmp_path, monkeypatch):
    # Build from a clean copy: no stale egg-info/dist, no writes into the real checkout.
    src_dir = tmp_path / "src_copy"
    src_dir.mkdir()
    for name in ("pyproject.toml", "README.md", "LICENSE", "MANIFEST.in"):
        if (ROOT / name).is_file():
            shutil.copy(ROOT / name, src_dir / name)
    for name in ("src", "tests"):
        shutil.copytree(ROOT / name, src_dir / name, ignore=shutil.ignore_patterns("__pycache__"))

    expected = {p.name: p.read_bytes() for p in (src_dir / "tests").glob("*.py")}
    assert "conftest.py" in expected

    import setuptools.build_meta as backend

    monkeypatch.chdir(src_dir)
    out_dir = tmp_path / "dist"
    out_dir.mkdir()
    archive = out_dir / backend.build_sdist(str(out_dir))

    with tarfile.open(archive, "r:gz") as tar:
        members = {m.name.split("/", 1)[1]: m for m in tar.getmembers() if "/" in m.name}
        missing = {f"tests/{n}" for n in expected} - members.keys()
        assert not missing, f"sdist missing {sorted(missing)}; has {sorted(members)}"
        for name, body in expected.items():
            assert tar.extractfile(members[f"tests/{name}"]).read() == body, name
