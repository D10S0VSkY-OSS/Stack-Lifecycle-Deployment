# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The container profile as Kubernetes objects: one Job per job, its document in a
Secret (a Job has no stdin), and a NetworkPolicy that keeps it off SLD's services.

Builder only (no cluster to run it against yet); not in runners.RUNNERS until a
runner submits these and relays the pod's log the way ContainerRunner relays stdout.
"""

from src.worker.runners.container import ContainerProfile
from src.worker.security.aws_endpoint import ALLOWLIST_ENV

JOB_LABEL = {"sld.io/role": "job"}
REMOTE_STATE = {"app.kubernetes.io/name": "sld-remote-state"}
STATE_PORT = {"protocol": "TCP", "port": 8080}
RESTRICTED = {
    "runAsNonRoot": True,
    "runAsUser": 10000,
    "runAsGroup": 10000,
    "readOnlyRootFilesystem": True,
    "allowPrivilegeEscalation": False,
    "capabilities": {"drop": ["ALL"]},
    "seccompProfile": {"type": "RuntimeDefault"},
}


def _volumes(profile: ContainerProfile, secret: str) -> list[dict]:
    return [
        {"name": "work", "emptyDir": {"medium": "Memory", "sizeLimit": profile.work_size}},
        {"name": "tmp", "emptyDir": {"medium": "Memory", "sizeLimit": profile.work_size}},
        {"name": "job", "secret": {"secretName": secret, "defaultMode": 0o400}},
    ]


def _container(profile: ContainerProfile) -> dict:
    return {
        "name": "job",
        "image": profile.image,
        "command": ["sh", "-c", "python -m src.worker.runners.job_main < /job/document.json"],
        "env": [
            {"name": "HOME", "value": "/work"},
            {"name": "SLD_WORK_DIR", "value": "/work"},
            {"name": "SLD_LOG_SINK", "value": "stdout"},
            {"name": "SLD_REMOTE_STATE", "value": profile.remote_state},
            {"name": ALLOWLIST_ENV, "value": profile.endpoint_allowlist},
        ],
        "resources": {"limits": {"cpu": profile.cpus, "memory": profile.memory}},
        "securityContext": RESTRICTED,
        "volumeMounts": [
            {"name": "work", "mountPath": "/work"},
            {"name": "tmp", "mountPath": "/tmp"},
            {"name": "job", "mountPath": "/job", "readOnly": True},
        ],
    }


def job_manifests(profile: ContainerProfile, name: str, document: bytes) -> list[dict]:
    """Secret + Job; the Job's pod has no service account token and is never retried."""
    secret = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"name": name, "labels": JOB_LABEL},
        "stringData": {"document.json": document.decode()},
    }
    pod = {
        "metadata": {"labels": JOB_LABEL},
        "spec": {
            "restartPolicy": "Never",
            "automountServiceAccountToken": False,
            "enableServiceLinks": False,
            "containers": [_container(profile)],
            "volumes": _volumes(profile, name),
        },
    }
    job = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": name, "labels": JOB_LABEL},
        "spec": {"backoffLimit": 0, "ttlSecondsAfterFinished": 300, "template": pod},
    }
    return [secret, job]


def job_network_policy(private_ranges: list[str]) -> dict:
    """Jobs reach DNS, the remote state, and the internet minus private_ranges (the
    cluster, the VPC): never Postgres, Redis, the API or another job."""
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "NetworkPolicy",
        "metadata": {"name": "sld-jobs"},
        "spec": {
            "podSelector": {"matchLabels": JOB_LABEL},
            "policyTypes": ["Ingress", "Egress"],
            "ingress": [],
            "egress": [
                {"ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}]},
                {"to": [{"ipBlock": {"cidr": "0.0.0.0/0", "except": private_ranges}}]},
                {"to": [{"podSelector": {"matchLabels": REMOTE_STATE}}], "ports": [STATE_PORT]},
            ],
        },
    }
