# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Agent-driven reconciliation of brownfield import config (OPTIONAL, default off).

After `plan -generate-config-out` writes generated.tf, this refines the config
until `terraform plan` shows zero changes (only imports). Design goal — HARD
GUARANTEE: the agent can NEVER touch (let alone destroy) the imported infra:

  1. The agent gets NO execution tools at all (no Bash): only Read / Edit /
     Write / Glob / Grep over the run dir. It edits generated.tf; nothing else.
  2. Every terraform invocation happens OUTSIDE the agent, in a deterministic
     loop here, with a FIXED argv (`plan` only, shell=False). apply/destroy are
     not reachable from this module by construction.
  3. Cloud credentials are materialised only for that outer plan subprocess
     (same secret()/scrub dance the pipeline uses) and are scrubbed from the
     process env before the agent ever runs — the agent's subprocess inherits
     an env without cloud credentials.

Disabled unless SLD_IMPORT_RECONCILE is truthy. Requires extra runtime deps
(claude-agent-sdk, Node + @anthropic-ai/claude-code, ANTHROPIC_*/LITELLM_*
routing env). If anything is missing it degrades to a no-op result and the
import still succeeds.

NOTE (design): reconciling to zero-diff produces a clean config, but the apply
that binds state still needs that config PERSISTED in the stack (a git MR to the
stacks repo). That commit step is intentionally out of scope — this module only
proves a zero-diff config exists and returns it.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import os
import re
import subprocess

logger = logging.getLogger(__name__)

_MAX_AGENT_ROUNDS = 5
_PLAN_TIMEOUT = 600
_ZERO_DIFF = re.compile(r"0 to add, 0 to change, 0 to destroy")


def enabled() -> bool:
    return (os.getenv("SLD_IMPORT_RECONCILE", "off") or "off").strip().lower() in (
        "on",
        "1",
        "true",
    )


def _export_claude_env() -> None:
    """Route the Claude Code CLI through the configured gateway (same as the
    agents service): reuse LITELLM_* if ANTHROPIC_* aren't set."""
    base = os.getenv("ANTHROPIC_BASE_URL") or os.getenv("LITELLM_BASE_URL")
    token = os.getenv("ANTHROPIC_AUTH_TOKEN") or os.getenv("LITELLM_API_KEY")
    model = os.getenv("ANTHROPIC_MODEL") or os.getenv("LITELLM_MODEL")
    if base:
        os.environ["ANTHROPIC_BASE_URL"] = base
    if token:
        os.environ["ANTHROPIC_AUTH_TOKEN"] = token
        os.environ.pop("ANTHROPIC_API_KEY", None)
    if model:
        os.environ["ANTHROPIC_MODEL"] = model
    os.environ.setdefault("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", "1")


_SYSTEM = (
    "You are reconciling a brownfield Terraform import. The working directory "
    "has `imports.tf` (import {} blocks) and `generated.tf` (config produced by "
    "`plan -generate-config-out`). You will be given the current `terraform "
    "plan` output. Your ONLY job is to EDIT `generated.tf` (and only that file) "
    "so the next plan shows ONLY imports and `0 to add, 0 to change, 0 to "
    "destroy`. You cannot run commands — the operator re-runs the plan for you "
    "after each edit. Never edit imports.tf, the backend, or the stack's own "
    "*.tf files."
)


def _run_plan(run_dir: str, tf_bin: str, var_file: str, env: dict) -> tuple[bool, str]:
    """One fixed-argv `terraform plan` (never apply/destroy). Returns
    (zero_diff, tail_of_output)."""
    cmd = [tf_bin, "plan", "-input=false", "-no-color", f"-var-file={var_file}"]
    try:
        proc = subprocess.run(  # noqa: S603 — fixed argv, shell=False
            cmd, cwd=run_dir, env=env, capture_output=True, text=True, timeout=_PLAN_TIMEOUT
        )
        out = (proc.stdout or "") + (proc.stderr or "")
    except Exception as err:  # noqa: BLE001
        return False, f"plan failed to run: {err}"
    return bool(_ZERO_DIFF.search(out)), out[-8000:]


async def _agent_edit(run_dir: str, plan_output: str, max_turns: int) -> str:
    from claude_agent_sdk import ClaudeAgentOptions, query  # lazy: optional dep

    options = ClaudeAgentOptions(
        system_prompt=_SYSTEM,
        model=os.environ.get("ANTHROPIC_MODEL"),
        cwd=run_dir,
        # HARD GUARD: no Bash / no execution tools — the agent can only edit
        # files in the run dir. Deleting infra is impossible by construction.
        allowed_tools=["Read", "Write", "Edit", "Glob", "Grep"],
        disallowed_tools=["Bash", "WebFetch", "WebSearch"],
        setting_sources=[],
        max_turns=max_turns,
    )
    prompt = (
        "Current `terraform plan` output (edit generated.tf so the next plan is "
        "zero-diff):\n\n```\n" + plan_output + "\n```"
    )
    chunks = []
    async for msg in query(prompt=prompt, options=options):
        content = getattr(msg, "content", None)
        if isinstance(content, list):
            for b in content:
                t = getattr(b, "text", None)
                if t and type(msg).__name__ == "AssistantMessage":
                    chunks.append(t)
        if type(msg).__name__ == "ResultMessage":
            r = getattr(msg, "result", None)
            if r:
                chunks.append(r)
    return "\n".join(chunks).strip()


def _run_sync(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(lambda: asyncio.run(coro)).result()


def reconcile_run_dir(
    run_dir: str,
    tf_bin: str,
    var_file: str,
    params=None,
    max_turns: int = 20,
) -> dict:
    """Best-effort. Returns {"reconciled": bool, "detail": str, "config": str|None}.
    Never raises into the caller — a failed/absent reconcile leaves the import as-is.

    `params` is the pipeline's DeployParams; it is required to materialise the
    cloud credentials for the OUTER plan loop (the agent itself never sees them).
    """
    if not enabled():
        return {
            "reconciled": False,
            "detail": "disabled (SLD_IMPORT_RECONCILE off)",
            "config": None,
        }

    plan_env = None
    try:
        if params is not None:
            from src.worker.application.tool_env import job_credentials, tool_env

            # The same allowlisted env a job's tool gets: never the worker's own.
            plan_env = tool_env(params, job_credentials(params))
    except Exception as err:  # noqa: BLE001
        logger.warning("reconcile: could not materialise plan credentials: %s", err)
        plan_env = None

    try:
        _export_claude_env()
        detail_parts: list[str] = []
        reconciled = False
        for round_no in range(1, _MAX_AGENT_ROUNDS + 1):
            if plan_env is None:
                detail_parts.append("no credentials for the outer plan loop; skipping")
                break
            zero, plan_out = _run_plan(run_dir, tf_bin, var_file, plan_env)
            if zero:
                reconciled = True
                detail_parts.append(f"zero-diff at round {round_no}")
                break
            summary = _run_sync(_agent_edit(run_dir, plan_out, max_turns))
            detail_parts.append(f"round {round_no}: {summary[-400:]}")
        else:
            detail_parts.append(f"not zero-diff after {_MAX_AGENT_ROUNDS} rounds")

        config = None
        gen = os.path.join(run_dir, "generated.tf")
        if os.path.isfile(gen):
            config = open(gen, encoding="utf-8", errors="ignore").read()
        return {
            "reconciled": reconciled,
            "detail": " | ".join(detail_parts)[-2000:],
            "config": config,
        }
    except Exception as err:  # noqa: BLE001
        logger.warning("import reconcile unavailable/failed: %s", err)
        return {"reconciled": False, "detail": f"reconcile error: {err}", "config": None}
    finally:
        try:
            if params is not None:
                from src.worker.security.providers_credentials import unsecret

                unsecret(
                    params.stack_name, params.environment, params.squad, params.name, params.secreto
                )
        except Exception:  # noqa: BLE001
            pass
