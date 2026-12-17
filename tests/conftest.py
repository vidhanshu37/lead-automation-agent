import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

import pytest

from app.db import engine, meta


@pytest.fixture(autouse=True)
def fresh_db():
    meta.drop_all(engine)
    meta.create_all(engine)