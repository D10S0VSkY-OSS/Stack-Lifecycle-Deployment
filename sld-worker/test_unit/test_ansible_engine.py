# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from src.worker.domain.interfaces.engine import EngineOptionsError, Workspace
from src.worker.providers.engines.ansible import INVENTORY_FILE, VARS_FILE, AnsibleEngine
from test_unit.conftest import with_engine

ENGINE = AnsibleEngine()
EVIL = "{{ lookup('pipe', 'echo PWNED') }}"


@pytest.fixture
def ansible(params):
    return with_engine(params, "ansible")


def test_plan_is_check_mode_and_apply_runs_it(ansible, workspace):
    plan = ENGINE.commands("plan", ansible, workspace)
    apply = ENGINE.commands("apply", ansible, workspace)
    assert plan == [[*apply[0], "--check", "--diff"]]
    assert apply[0][0] == "/bin-cache/ansible-playbook" and apply[0][-1] == "site.yml"
    assert ["-e", f"@{VARS_FILE}"] == apply[0][3:5]
    assert "destroy" not in ENGINE.actions and "drift" not in ENGINE.actions


def test_requirements_are_installed_first(ansible, workspace):
    (workspace.path / "requirements.yml").write_text("collections: []\n")
    first = ENGINE.commands("apply", ansible, workspace)[0]
    assert first[1:] == ["install", "-r", "requirements.yml"]


@pytest.mark.parametrize(
    "options",
    [{"playbook": "../x.yml"}, {"inventory": "/etc/hosts"}, {"tags": ["a b"]}, {"other": 1}],
)
def test_bad_options_are_refused(options):
    with pytest.raises(EngineOptionsError):
        ENGINE.validate_options(options)


def test_limit_and_tags_cannot_become_flags(ansible, workspace):
    tuned = with_engine(ansible, "ansible", limit="-k", tags=["web"])
    argv = ENGINE.commands("apply", tuned, workspace)[0]
    assert "--limit=-k" in argv and "--tags=web" in argv


def test_variables_are_written_unsafe(ansible, workspace):
    tuned = ansible.model_copy(update={"variables": {"x": EVIL, "n": {"k": [EVIL, 3]}}})
    ENGINE.write_variables(tuned, workspace)
    text = (workspace.path / VARS_FILE).read_text()
    assert text.count("!unsafe") == 2  # both strings, nested included; never a key or number


def test_the_inventory_names_the_ssh_server_only_for_an_ssh_account(ansible, workspace):
    ENGINE.write_variables(ansible, workspace)
    assert yaml.safe_load((workspace.path / INVENTORY_FILE).read_text()) == {"all": {"hosts": {}}}
    ssh = ansible.model_copy(update={"secreto": {"host": "h", "private_key": "k"}})
    ENGINE.write_variables(ssh, workspace)
    hosts = yaml.safe_load((workspace.path / INVENTORY_FILE).read_text())["all"]["hosts"]
    assert "SLD_SSH_KNOWN_HOSTS" in hosts["server"]["ansible_ssh_common_args"]


def test_discovered_variables_are_the_play_vars(ansible, workspace):
    (workspace.path / "site.yml").write_text(
        "- hosts: all\n  vars:\n    port: 80\n    name: web\n    enabled: true\n"
        "    secret: !vault |\n      x\n    path: /opt/{{ name }}\n"
        "    a: &a [1, 2]\n    b: [*a, *a]\n  tasks: []\n"
    )
    found = ENGINE.discover_variables(ansible, workspace)["variable"]
    # templates, vaulted values, lists and maps are never offered: the form sends
    # defaults back as extra vars, and aliases would multiply when serialised
    assert found == {
        "port": {"default": 80},
        "name": {"default": "web"},
        "enabled": {"default": True},
    }


def test_outputs_come_from_the_file_the_playbook_wrote(ansible, workspace):
    workspace.outputs_file.parent.mkdir()
    workspace.outputs_file.write_text(json.dumps({"url": "https://x"}))
    assert ENGINE.outputs(ansible, workspace, {}) == {"url": "https://x"}


PLAYBOOK_BIN = Path(sys.executable).parent / "ansible-playbook"  # the dev extra's


def test_a_templated_variable_never_runs(ansible, tmp_path):
    """The real tool: the value prints as text, the command never runs."""
    workspace = Workspace(tmp_path, binaries=tmp_path)
    tuned = ansible.model_copy(update={"variables": {"x": EVIL}})
    ENGINE.write_variables(tuned, workspace)
    (tmp_path / "site.yml").write_text("- hosts: localhost\n  tasks:\n    - debug: var=x\n")
    argv = [str(PLAYBOOK_BIN), "-i", INVENTORY_FILE, "-e", f"@{VARS_FILE}", "site.yml"]
    done = subprocess.run(argv, cwd=tmp_path, capture_output=True, text=True, check=True)
    assert "PWNED" not in done.stdout.replace(EVIL, "")


@pytest.mark.parametrize("name", ["ansible_connection", "ansible_ssh_common_args", "ANSIBLE_HOST"])
def test_variables_cannot_set_ansible_settings(ansible, workspace, name):
    tuned = ansible.model_copy(update={"variables": {name: "local", "ok": 1}})
    with pytest.raises(EngineOptionsError, match=name):
        ENGINE.write_variables(tuned, workspace)
    assert not (workspace.path / VARS_FILE).exists()


def test_a_templated_key_never_runs(ansible, tmp_path):
    """Keys stay untagged (they are names); a nested one is still never templated."""
    workspace = Workspace(tmp_path, binaries=tmp_path)
    tuned = ansible.model_copy(update={"variables": {"d": {EVIL: 1}}})
    ENGINE.write_variables(tuned, workspace)
    (tmp_path / "site.yml").write_text("- hosts: localhost\n  tasks:\n    - debug: var=d\n")
    argv = [str(PLAYBOOK_BIN), "-i", INVENTORY_FILE, "-e", f"@{VARS_FILE}", "site.yml"]
    done = subprocess.run(argv, cwd=tmp_path, capture_output=True, text=True, check=True)
    assert "lookup('pipe'" in done.stdout and "PWNED" not in done.stdout.replace(EVIL, "")
