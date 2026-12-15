# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import base64
import importlib
import logging
import os
import re
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException

from configs.storage import settings
from helpers import state_token

# Two credentials. The shared SLD_REMOTE_STATE_TOKEN is the API's and opens any key
# (Bearer). A job gets a per-job token (helpers/state_token.py, minted by the API with
# SLD_STATE_TOKEN_KEY) that opens only its own state key and lock, until it expires;
# terraform sends it as the HTTP Basic password. Neither set = every call is refused
# (fail closed); there is no open mode.
_RM_TOKEN = (os.getenv("SLD_REMOTE_STATE_TOKEN") or "").strip()
_JOB_KEY = (os.getenv("SLD_STATE_TOKEN_KEY") or "").strip().encode()
_STATE_ID = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,299}$")


def _presented(authorization: str | None) -> str:
    if not authorization:
        return ""
    if authorization.startswith("Bearer "):
        return authorization[7:].strip()
    if authorization.startswith("Basic "):
        try:
            decoded = base64.b64decode(authorization[6:]).decode("utf-8", "ignore")
        except ValueError:
            return ""
        return decoded.split(":", 1)[1] if ":" in decoded else decoded
    return ""


def require_token(id: str, authorization: str | None = Header(default=None)):
    if not _STATE_ID.match(id):  # a key is a single path segment, never a path
        raise HTTPException(status_code=404)
    presented = _presented(authorization)
    if _RM_TOKEN and presented and secrets.compare_digest(presented, _RM_TOKEN):
        return
    if _JOB_KEY and presented and state_token.opens(_JOB_KEY, presented, id):
        return
    raise HTTPException(status_code=401, detail="remote-state: unauthorized")


logging.basicConfig(format="%(levelname)s: %(message)s", level=logging.INFO)
logging.info("remote state backend: %s", settings.SLD_STORAGE_BACKEND)

# local | s3 | gcp | azure | mongodb: one module each under storage/, imported on demand.
remote_state = importlib.import_module(f"storage.{settings.SLD_STORAGE_BACKEND.lower()}").build()
app = FastAPI(
    title=f"RemoteState {settings.BRAND_NAME} {settings.SLD_RM_VER} ",
    version=f"{settings.SLD_RM_VER}",
    description="Terraform HTTP state backend over a disk, S3, GCS, Azure Blob or MongoDB",
)


@app.get("/", tags=["Remote_state"])
def health():
    return {"status": "healthy"}


@app.get("/terraform_state/{id}", tags=["Remote_state"])
def get_tfstate(id: str, _=Depends(require_token)):
    result = remote_state.get(id)
    if not result:
        raise HTTPException(status_code=404)
    return result


@app.post("/terraform_state/{id}", tags=["Remote_state"])
def post_tfstate(id: str, tfstate: dict, _=Depends(require_token)):
    remote_state.put(id, tfstate)
    return {}


@app.put("/terraform_lock/{id}", tags=["Remote_state"])
def put_tfstate(id: str, tfstate: dict, _=Depends(require_token)):
    success, info = remote_state.lock(id, tfstate)
    if not success:
        raise HTTPException(status_code=423)
    return info


@app.delete("/terraform_lock/{id}", tags=["Remote_state"])
def delete_tfstate(id: str, _=Depends(require_token)):
    tfstate = {}
    if not remote_state.unlock(id, tfstate):
        raise HTTPException(status_code=404)
    return {}
