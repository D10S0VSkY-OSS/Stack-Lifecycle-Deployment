# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import logging
import os
import subprocess

import redis

from config.api import settings

redis_client = redis.Redis(host=settings.CACHE_SERVER, port=6379, db=15)
# In a job container (runners/container.py) there is no route to Redis: lines go to
# stdout with this prefix and the dispatcher relays them to the task's channel.
LOG_PREFIX = "SLD_LOG "


def publish(channel: str, line: str) -> None:
    if os.getenv("SLD_LOG_SINK") == "stdout":
        print(f"{LOG_PREFIX}{line}", flush=True)
        return
    try:
        redis_client.publish(channel, line)
    except Exception as err:
        logging.error(f"Error publish redis: {err}")


def command(command, channel: str, cwd: str | None = None, env: dict | None = None):
    """Run an IaC command. `command` is an argv LIST (shell=False — closes the
    shell-injection vector). `cwd` runs it in the deploy dir without mutating the
    process working directory (no os.chdir race). `env` passes the cloud creds
    explicitly instead of relying on a globally-polluted os.environ."""
    try:
        if isinstance(command, str):  # back-compat: split a legacy string safely
            import shlex

            command = shlex.split(command)
        run_env = env if env is not None else dict(os.environ)
        output_lines = []
        printable = " ".join(command)
        command_description = f"Executing command: {printable}"
        output_lines.append("-" * 80)
        output_lines.append(command_description)
        output_lines.append("-" * 80)
        publish(channel, "-" * 80)
        publish(channel, command_description)
        publish(channel, "-" * 80)

        # Confirm (secret-safely) which cloud credentials the terraform/tofu
        # subprocess will receive — the final proof of whether creds reached it.
        _ak = run_env.get("AWS_ACCESS_KEY_ID")
        logging.info(
            "[creds][env] before exec | AWS_ACCESS_KEY_ID=%s | AWS_SECRET_ACCESS_KEY=%s | "
            "AWS_SESSION_TOKEN=%s | AWS_DEFAULT_REGION=%s | ARM_CLIENT_ID=%s | GOOGLE_CLOUD_KEYFILE_JSON=%s",
            (f"{_ak[:4]}…(len={len(_ak)})" if _ak else "<MISSING>"),
            ("set" if run_env.get("AWS_SECRET_ACCESS_KEY") else "<MISSING>"),
            ("set" if run_env.get("AWS_SESSION_TOKEN") else "<none>"),
            run_env.get("AWS_DEFAULT_REGION") or "<MISSING>",
            ("set" if run_env.get("ARM_CLIENT_ID") else "<none>"),
            (run_env.get("GOOGLE_CLOUD_KEYFILE_JSON") or "<none>"),
        )

        process = subprocess.Popen(
            command,
            shell=False,
            cwd=cwd,
            env=run_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        logging.info("#" * 80)
        for line in process.stdout:
            if "[DEBUG]" not in line:
                cleaned_line = line.strip()
                output_lines.append(cleaned_line)
                logging.info(cleaned_line)
                publish(channel, cleaned_line)

        logging.info("#" * 80)

        process.wait()

        if process.returncode == 0:
            logging.info(f"Command {printable} executed successfully.")
        else:
            logging.error(
                f"Error executing the command {printable}. Exit code: {process.returncode}"
            )
        return process.returncode, output_lines
    except subprocess.CalledProcessError as err:
        logging.error(f"Error execute command code: {err.returncode}. Error:\n{err.stderr}")
        return err.returncode, err.stderr
