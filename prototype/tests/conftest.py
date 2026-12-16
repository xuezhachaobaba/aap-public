import pytest

from aap.demo.seed import seed
from aap.registry import Registry
from aap.trust import ReputationLedger, ReviewPipeline


@pytest.fixture
def store(tmp_path):
    return tmp_path / "store"


@pytest.fixture
def registry(store):
    reg = Registry(store)
    seed(reg)
    return reg


@pytest.fixture
def pipeline(registry):
    return ReviewPipeline(registry, ReputationLedger())
