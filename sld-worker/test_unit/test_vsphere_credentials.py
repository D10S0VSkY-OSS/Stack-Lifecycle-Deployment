from cryptography.fernet import Fernet

from config.api import settings
from src.worker.security.providers_credentials import vsphere_environment


def _sealed(value: str) -> str:
    return Fernet(settings.SECRET_VAULT).encrypt(value.encode()).decode()


def test_a_vsphere_account_becomes_the_providers_environment():
    secreto = {
        "vcenter": "vcenter.example.com",
        "datacenter": "dc1",
        "use_unverified_ssl": False,
        "user": _sealed("administrator@vsphere.local"),
        "password": _sealed("s3cret"),
    }
    env = vsphere_environment(secreto)
    assert env["VSPHERE_SERVER"] == "vcenter.example.com"
    assert env["VSPHERE_USER"] == "administrator@vsphere.local"
    assert env["VSPHERE_PASSWORD"] == "s3cret"
    assert env["VSPHERE_ALLOW_UNVERIFIED_SSL"] == "false"
    assert env["TF_VAR_sld_vsphere_datacenter"] == "dc1"
    assert (
        vsphere_environment(secreto | {"use_unverified_ssl": True})["VSPHERE_ALLOW_UNVERIFIED_SSL"]
        == "true"
    )
