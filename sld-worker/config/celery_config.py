# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import os
from urllib.parse import quote

from celery import Celery

celery_app = None
# Credentials are URL-encoded so passwords with reserved chars (@ : / ? # ...) don't
# break the broker/backend URLs. Host/port/db are left as-is (not credentials).
# Rabbit broker config
BROKER_USER = quote(os.getenv("BROKER_USER", ""), safe="")
BROKER_PASSWD = quote(os.getenv("BROKER_PASSWD", ""), safe="")
BROKER_SERVER = os.getenv("BROKER_SERVER", "redis")  # use rabbit or redis
BROKER_SERVER_PORT = os.getenv(
    "BROKER_SERVER_PORT", "6379"
)  # use por 6379 for redis or 5672 for RabbitMQ
BROKER_TYPE = os.getenv("BROKER_TYPE", "redis")  # use amqp for RabbitMQ or redis
# Result backend config
BACKEND_TYPE = os.getenv("BACKEND_TYPE", "db+postgresql+psycopg")
BACKEND_USER = quote(os.getenv("BACKEND_USER", "root"), safe="")
BACKEND_PASSWD = quote(os.getenv("BACKEND_PASSWD", "123"), safe="")
BACKEND_SERVER = os.getenv("BACKEND_SERVER", "pgdb")
BACKEND_DB = os.getenv("BACKEND_DB", "restapi")

if not bool(os.getenv("DOCKER")):  # if running example without docker
    celery_app = Celery(
        "worker",
        backend=f"{BACKEND_TYPE}://{BACKEND_USER}:{BACKEND_PASSWD}@{BACKEND_SERVER}/{BACKEND_DB}",
        broker=f"{BROKER_TYPE}://{BROKER_USER}:{BROKER_PASSWD}@{BROKER_SERVER}:{BROKER_SERVER_PORT}//",
    )
    celery_app.conf.task_routes = {"app.worker.celery_worker.test_celery": "api-queue"}
else:  # running example with docker
    celery_app = Celery(
        "worker",
        backend=f"{BACKEND_TYPE}://{BACKEND_USER}:{BACKEND_PASSWD}@{BACKEND_SERVER}/{BACKEND_DB}",
        broker=f"{BACKEND_TYPE}://{BROKER_USER}:{BROKER_PASSWD}@{BROKER_SERVER}:{BROKER_SERVER_PORT}//",
    )
    celery_app.conf.task_routes = {"app.app.worker.celery_worker.test_celery": "api-queue"}

celery_app.conf.update(task_track_started=True)
celery_app.conf.update(result_extended=True)
# JSON only, on every service that touches the DB result backend (all on Celery
# 5.7, which stores the result column encoded with result_serializer). Rows
# pickled by Celery <=5.6 are still read: 5.7 falls back to unpickling only
# payloads with the pickle marker from this internal DB; they expire with
# SLD_RESULT_EXPIRE.
celery_app.conf.update(task_serializer="json", result_serializer="json", accept_content=["json"])
celery_app.conf.broker_transport_options = {"visibility_timeout": 28800}  # 8 hours.
celery_app.conf.result_expires = os.getenv("SLD_RESULT_EXPIRE", "259200")
celery_app.conf.broker_connection_retry_on_startup = True
