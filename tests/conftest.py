import pytest

from plainsight import Reader


@pytest.fixture(scope="session")
def reader():
    with Reader() as r:
        yield r
