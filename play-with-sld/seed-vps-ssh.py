#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An ssh (VPS) cloud account, the vps-ssh (Terraform) and ansible-vps (Ansible) example
stacks and one deployment of each, writing a file on the compose "VPS" (vps-sshd). Re-runnable; local only.

Run seed-v2-workspace.py first (workspace, project, environment). Make a throwaway
key outside the repository, start vps-sshd with its public half, and pass the host
key it made (it changes whenever the container is recreated):
    ssh-keygen -t ed25519 -N '' -f "$TMP/id_ed25519"
    SLD_VPS_AUTHORIZED_KEY="$(cat "$TMP/id_ed25519.pub")" docker compose ... up -d --no-deps vps-sshd
    SLD_PASSWORD=... SLD_VPS_KEY_FILE="$TMP/id_ed25519" \\
    SLD_VPS_HOST_KEY="$(docker compose ... exec vps-sshd cat /etc/ssh/ssh_host_ed25519_key.pub)" \\
    ./play-with-sld/seed-vps-ssh.py
"""

import importlib.util
import os
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "seed_v2", Path(__file__).with_name("seed-v2-workspace.py")
)
seed = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seed)

ACCOUNT = "vps-local"
STACK = {
    "name": "vps-hello-file", "git_repo": "git://git-examples/sld-examples.git",
    "branch": "main", "project_path": "vps-ssh", "tf_version": "1.6.5",
    "description": "Writes a file on a server over SSH (the compose vps-sshd)",
}  # fmt: skip
ANSIBLE_STACK = {
    "name": "vps-ansible-hello", "git_repo": "git://git-examples/sld-examples.git",
    "branch": "main", "project_path": "ansible-vps", "iac_type": "ansible",
    "tf_version": "2.22.1", "description": "Ansible: writes a file on the compose vps-sshd",
}  # fmt: skip


def vps_account(token: str, project: dict, environment: dict) -> dict:
    settings = {"host": "vps-sshd", "port": "22", "user": "deploy",
                "host_key": os.environ["SLD_VPS_HOST_KEY"]}  # fmt: skip
    credentials = {"private_key": Path(os.environ["SLD_VPS_KEY_FILE"]).read_text()}
    body = {
        "provider": "ssh", "name": ACCOUNT, "settings": settings, "credentials": credentials,
        "bindings": [{"project": project["id"], "environment": environment["id"]}],
    }  # fmt: skip
    found = seed.ensure(token, "/cloud-accounts", body, lambda a: a["name"] == ACCOUNT)
    if found["settings"].get("host_key") != " ".join(settings["host_key"].split()[:2]):
        # A recreated vps-sshd has a new host key: pin it (and the key) again.
        status, found = seed.call("PATCH", f"{seed.WS}/cloud-accounts/{found['id']}", token,
                                  {"settings": settings, "credentials": credentials})  # fmt: skip
        print(f"PATCH {ACCOUNT}: {status}")
    return found


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)
    token = seed.login()
    match = lambda slug: lambda item: item["slug"] == slug  # noqa: E731
    project = seed.ensure(token, "/projects", {"name": "Platform", "slug": "platform"},
                          match("platform"))  # fmt: skip
    environment = seed.ensure(token, "/environments", {"name": "dev", "slug": "dev"}, match("dev"))
    print("account", vps_account(token, project, environment)["status"])
    seed.ensure(token, "/stacks", STACK | {"projects": [project["slug"]]},
                lambda s: s["name"] == STACK["name"])  # fmt: skip
    status, row = seed.deployment(token, "hello-vps", "", project, environment, STACK["name"],
                                  "vps-ssh", {"message": "hello from SLD"})  # fmt: skip
    print(f"hello-vps: {status}", seed.wait(token, row["task_id"]) if row.get("task_id") else row)
    seed.ensure(token, "/stacks", ANSIBLE_STACK | {"projects": [project["slug"]]},
                lambda s: s["name"] == ANSIBLE_STACK["name"])  # fmt: skip
    status, row = seed.deployment(token, "ansible-hello", "", project, environment,
                                  ANSIBLE_STACK["name"], "ansible-vps",
                                  {"message": "hello from Ansible"})  # fmt: skip
    print(f"ansible-hello: {status}", seed.wait(token, row["task_id"]) if row.get("task_id") else row)


if __name__ == "__main__":
    main()
