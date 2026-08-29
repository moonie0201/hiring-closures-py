import gzip

import httpx
import pytest

from hiring_closures import parse

# Three days, three companies, one gap. Day one is each board's baseline (added empty);
# sortahq has no 2026-08-28 row, so the summary denominator and the "last N days
# present" window are both exercised.
SAMPLE_CSV = """d,provider,company,open,added,removed
2026-08-26,greenhouse,acme,10,,0
2026-08-27,greenhouse,acme,9,1,2
2026-08-28,greenhouse,acme,7,0,2
2026-08-26,lever,globex,4,,0
2026-08-27,lever,globex,5,1,0
2026-08-28,lever,globex,5,0,0
2026-08-26,ashby,sortahq,2,,0
2026-08-27,ashby,sortahq,1,0,1
"""


@pytest.fixture
def sample_csv() -> str:
    return SAMPLE_CSV


@pytest.fixture
def sample_gz() -> bytes:
    return gzip.compress(SAMPLE_CSV.encode())


@pytest.fixture
def rows():
    return parse(SAMPLE_CSV)


@pytest.fixture
def mock_client(sample_gz):
    """An httpx.Client that never touches the network."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(".csv.gz"):
            return httpx.Response(200, content=sample_gz)
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        yield client
