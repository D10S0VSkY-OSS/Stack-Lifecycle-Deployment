# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""State is never lost quietly: failures reach the caller and a lock has one holder."""

import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from storage.local import DiskStore  # noqa: E402
from storage.objects import StateStorage  # noqa: E402
from storage.s3 import S3Store  # noqa: E402


class FakeS3:
    """Just enough S3: conditional puts, missing keys and one injected failure."""

    def __init__(self):
        self.objects, self.fails = {}, None

    def _call(self, code=None):
        if code or self.fails:
            raise ClientError({"Error": {"Code": code or self.fails}}, "op")

    def get_object(self, Bucket, Key):
        self._call(None if Key in self.objects or self.fails else "NoSuchKey")
        return {"Body": type("Body", (), {"read": lambda _: self.objects[Key]})()}

    def put_object(self, Bucket, Key, Body, IfNoneMatch=None):
        self._call("PreconditionFailed" if IfNoneMatch and Key in self.objects else None)
        self.objects[Key] = Body

    def delete_object(self, Bucket, Key):
        self._call()
        del self.objects[Key]


@pytest.fixture(params=["disk", "s3"])
def state(request, tmp_path):
    store = DiskStore(str(tmp_path)) if request.param == "disk" else S3Store(FakeS3(), "b")
    return StateStorage(store)


def test_state_round_trip(state):
    assert state.get("a") is None
    state.put("a", {"serial": 1})
    state.put("a", {"serial": 2})
    assert state.get("a") == {"serial": 2}


def test_lock_has_one_holder_and_names_it(state):
    assert state.lock("a", {"ID": "one"})[0] is True
    assert state.lock("a", {"ID": "two"}) == (False, {"ID": "one"})
    assert state.unlock("a", {}) is True
    assert state.unlock("a", {}) is False


def test_only_one_of_many_concurrent_locks_wins(tmp_path):
    state = StateStorage(DiskStore(str(tmp_path)))
    with ThreadPoolExecutor(16) as pool:
        won = list(pool.map(lambda n: state.lock("a", {"ID": n})[0], range(64)))
    assert won.count(True) == 1


@pytest.mark.parametrize("call", [lambda s: s.get("a"), lambda s: s.put("a", {"x": 1})])
def test_a_failing_bucket_is_an_error_not_an_empty_state(call):
    s3 = FakeS3()
    s3.fails = "AccessDenied"
    with pytest.raises(ClientError):
        call(StateStorage(S3Store(s3, "b")))


def test_state_never_reaches_the_log(state, caplog):
    caplog.set_level(logging.DEBUG)
    state.put("a", {"password": "hunter2"})
    state.get("a")
    assert "hunter2" not in caplog.text
