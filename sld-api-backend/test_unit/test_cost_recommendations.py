# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cost recommendations read each account with its own credentials, never the API's."""

import json
import uuid
from types import SimpleNamespace

import pytest

from src.cloud_accounts.domain.providers import PROVIDERS
from src.cloud_accounts.infrastructure.sealing import seal
from src.cost_recommendations.application.recommend import recommend
from src.cost_recommendations.domain.advice import AccountNotUsable
from src.cost_recommendations.infrastructure.aws_opener import open_aws
from src.cost_recommendations.infrastructure.gcp_advisor import gcp_recommendations, open_gcp

WS = uuid.uuid4()


def _account(provider="aws", name="a", credentials=None, **settings):
    return SimpleNamespace(
        id=uuid.uuid4(),
        workspace_id=WS,
        name=name,
        provider=provider,
        mode="credentials",
        region="eu-west-1",
        settings=settings,
        sealed_secret=seal(credentials or {}, {}),
    )


def test_each_provider_with_an_advisor_is_advised_and_failures_stay_per_account():
    def refuse(_account):
        raise AccountNotUsable("no keys")

    def boom(_opened):
        raise RuntimeError("AccessDenied")

    openers = {"aws": lambda a: a.name, "gcp": refuse}
    advisors = {"aws": lambda opened: {"seen": opened}, "gcp": boom}
    accounts = [_account("aws", "ok"), _account("gcp", "g"), _account("azure", "z")]
    found = recommend(accounts, openers, advisors)
    assert [(f.account_name, f.advice, f.error) for f in found] == [
        ("ok", {"seen": "ok"}, None),
        ("g", {}, "no keys"),
    ]
    openers["aws"] = lambda a: (_ for _ in ()).throw(RuntimeError("AccessDenied"))
    assert "AccessDenied" in recommend(accounts[:1], openers, advisors)[0].error


class FakeSessions:
    def __init__(self):
        self.made, self.assumed = [], []

    def __call__(self, **keys):
        self.made.append(keys)
        return self

    def client(self, name, **_):
        assert name == "sts"
        return self

    def assume_role(self, **asked):
        self.assumed.append(asked)
        return {"Credentials": {"AccessKeyId": "T", "SecretAccessKey": "S", "SessionToken": "X"}}


def test_an_aws_account_opens_with_its_own_keys():
    sessions = FakeSessions()
    open_aws(_account(credentials={"access_key_id": "AK", "secret_access_key": "SK"}), sessions)
    assert sessions.made == [
        {"aws_access_key_id": "AK", "aws_secret_access_key": "SK", "region_name": "eu-west-1"}
    ]


def test_an_aws_role_is_assumed_with_the_workspace_external_id():
    sessions = FakeSessions()
    keys = {"access_key_id": "AK", "secret_access_key": "SK"}
    open_aws(_account(credentials=keys, role_arn="arn:aws:iam::1:role/r"), sessions)
    assert sessions.assumed[0]["ExternalId"] == f"sld-{WS}"
    assert sessions.made[-1]["aws_session_token"] == "X"


def test_an_account_with_no_keys_is_never_read_with_the_apis_own_role():
    sessions = FakeSessions()
    with pytest.raises(AccountNotUsable):
        open_aws(_account(credentials={}), sessions)
    assert sessions.made == []


def test_a_gcp_account_opens_with_the_keyfile_as_the_api_stores_it():
    keyfile = {"type": "service_account", "project_id": "p", "x": True}
    stored = PROVIDERS["gcp"].normalize({"gcloud_keyfile_json": json.dumps(keyfile)})
    assert open_gcp(_account("gcp", credentials=stored)) == keyfile


class FakeGoogle:
    """Answers by the end of the URL; a list is one answer per page."""

    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def get(self, url, params, timeout):
        self.asked.append(url)
        for part, pages in self.answers.items():
            if part in url:
                status, body = pages[int(params.get("pageToken", 0))]
                return SimpleNamespace(status_code=status, json=lambda body=body: body)
        return SimpleNamespace(status_code=200, json=dict)


def test_gcp_is_asked_only_for_the_zones_in_use_on_every_page():
    first = {"items": {"zones/us-east1-b": {"warning": {}}}, "nextPageToken": "1"}
    last = {"items": {"zones/europe-west1-b": {"instances": [{}]}, "regions/x": {"disks": [{}]}}}
    idle = {"recommendations": [{"description": "Stop vm-1"}]}
    google = FakeGoogle(
        {
            "aggregated/instances": [(200, first), (200, last)],
            "instance.IdleResourceRecommender": [(200, idle)],
        }
    )
    found = gcp_recommendations({"project_id": "p"}, lambda _keyfile: google)
    assert found == {"recommendations": [{"type": "idle VMs", "description": "Stop vm-1"}]}
    asked = [url for url in google.asked if "recommender." in url]
    assert len(asked) == 3 and all("/locations/europe-west1-b/" in url for url in asked)


def test_a_gcp_refusal_says_what_google_says():
    body = {"error": {"message": "API disabled"}}
    google = FakeGoogle({"aggregated/instances": [(403, body)]})
    with pytest.raises(AccountNotUsable, match="403: API disabled"):
        gcp_recommendations({"project_id": "p"}, lambda _keyfile: google)


def _account_on(acme, name, project, env):
    body = {
        "provider": "aws",
        "name": name,
        "credentials": {"access_key_id": "AK", "secret_access_key": "SK"},
        "bindings": [{"project": project, "environment": env}],
    }
    answer = acme["call"]("alice", "POST", "/cloud-accounts", body)
    assert answer.status_code == 201, answer.text


@pytest.fixture
def scoped(acme, monkeypatch):
    from src.cost_recommendations.infrastructure.http import routes

    monkeypatch.setitem(routes.OPENERS, "aws", lambda account: account.name)
    monkeypatch.setitem(routes.ADVISORS, "aws", lambda opened: {"read": opened})
    call = acme["call"]
    env = call("alice", "POST", "/environments", {"name": "dev"}).json()["id"]
    projects = {}
    for name in ("x", "y"):
        projects[name] = call("alice", "POST", "/projects", {"name": name}).json()["id"]
        _account_on(acme, f"acct-{name}", name, env)
    for key, permissions in (
        ("costs", ["budgets:read", "cloud-accounts:use"]),
        ("costs-only", ["budgets:read"]),
    ):
        call("alice", "POST", "/roles", {"key": key, "name": key, "permissions": permissions})
    return acme | {"projects": projects}


def _names(answer) -> list[str]:
    return [item["account_name"] for item in answer.json()["items"]]


def test_a_member_of_project_x_gets_only_x_accounts(scoped):
    scoped["grant"]("bob", "costs", project_id=scoped["projects"]["x"])
    answer = scoped["call"]("bob", "GET", "/cost-recommendations")
    assert answer.status_code == 200 and _names(answer) == ["acct-x"]
    assert answer.json()["items"][0]["advice"] == {"read": "acct-x"}
    assert _names(scoped["call"]("alice", "GET", "/cost-recommendations")) == ["acct-x", "acct-y"]


def test_without_cloud_accounts_use_it_is_403(scoped):
    scoped["grant"]("bob", "costs-only", project_id=scoped["projects"]["x"])
    assert scoped["call"]("bob", "GET", "/cost-recommendations").status_code == 403
    assert scoped["call"]("carol", "GET", "/cost-recommendations").status_code == 403
