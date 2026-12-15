# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import logging
from urllib.parse import quote

import pymongo
from pymongo.errors import DuplicateKeyError

from configs.mongo_db import settings

log = logging.getLogger(__name__)


class MongoStorage:
    """One document per state and one per lock. Keeps the layout of earlier releases,
    so it stores documents instead of going through `objects.StateStorage`."""

    def __init__(self, collection) -> None:
        self._states = collection

    def get(self, id: str):
        log.info("state_read %s", id)
        return self._states.find_one({"_id": id}, {"_id": 0})

    def put(self, id: str, info: dict) -> None:
        self._states.replace_one({"_id": id}, info, upsert=True)
        log.info("state_write %s", id)

    def lock(self, id: str, info: dict):
        key = f"{id}.lock"
        try:
            self._states.insert_one({**info, "_id": key})
        except DuplicateKeyError:
            return False, self._states.find_one({"_id": key}, {"_id": 0}) or {}
        log.info("lock %s", id)
        return True, id

    def unlock(self, id: str, info: dict) -> bool:
        log.info("unlock %s", id)
        return self._states.delete_one({"_id": f"{id}.lock"}).deleted_count == 1


def build() -> MongoStorage:
    user, password = quote(settings.MONGODB_USER, safe=""), quote(settings.MONGODB_PASSWD, safe="")
    client = pymongo.MongoClient(f"mongodb://{user}:{password}@{settings.MONGODB_URL}")
    return MongoStorage(client[settings.MONGODB_DB_NAME]["tf"])
