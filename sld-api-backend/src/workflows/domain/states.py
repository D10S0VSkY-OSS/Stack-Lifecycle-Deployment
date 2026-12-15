# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


# Node lifecycle within a run.
NODE_PENDING = "PENDING"  # not yet evaluated / waiting for deps
NODE_BLOCKED = "BLOCKED"  # a dependency failed
NODE_PENDING_APPROVAL = "PENDING_APPROVAL"  # ready but needs human approval
NODE_RUNNING = "RUNNING"  # deploy task in flight
NODE_SUCCESS = "SUCCESS"
NODE_FAILED = "FAILED"
NODE_SKIPPED = "SKIPPED"  # disabled

TERMINAL_NODE_STATES = {NODE_SUCCESS, NODE_FAILED, NODE_SKIPPED}

# Run lifecycle.
RUN_PENDING = "PENDING"
RUN_RUNNING = "RUNNING"
RUN_COMPLETED = "COMPLETED"
RUN_FAILED = "FAILED"
RUN_CANCELLED = "CANCELLED"
