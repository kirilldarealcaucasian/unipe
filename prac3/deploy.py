#!/usr/bin/env python3
"""Render and deploy one self-contained production Compose manifest from CI."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import paramiko

from deployment_envs import DEPLOYMENT_ENVS, validate_environment_file

REMOTE_DIRECTORY = "/home/felisha/wordybot"
REMOTE_STAGE_PREFIX = "/tmp/wordybot-deploy."
LOCAL_ENV_DIRECTORY = Path(__file__).resolve().parent / "env"
TOKEN_FILE = Path(__file__).resolve().parent / ".gitlab-env-sync-token"
VARIABLES_URL = "https://gitlab.com/api/v4/projects/kirilldarealcaucasian%2Fwordy/variables"


@dataclass(frozen=True)
class Deployment:
    ssh_host: str
    ssh_user: str
    ssh_private_key: Path
    image_tag: str
    compose_template: Path
    environment_files: dict[str, Path]


def deploy_production(deployment: Deployment) -> None:
    """Render, stage, apply, and clean up one production release."""
    with tempfile.TemporaryDirectory(prefix="wordy-deploy-") as temporary_directory:
        local_stage_directory = Path(temporary_directory)
        prepare_release_manifest(deployment, local_stage_directory)
        with connect_to_production(deployment) as ssh_client:
            remote_stage_directory = stage_release_manifest(ssh_client, local_stage_directory)
            try:
                apply_staged_release(ssh_client, deployment, remote_stage_directory)
            finally:
                execute_remote_command(ssh_client, ["rm", "-rf", remote_stage_directory])


def load_deployment() -> Deployment:
    """Load the release configuration supplied by GitLab CI."""
    return Deployment(
        ssh_host=os.environ["PROD_SSH_HOST"],
        ssh_user=os.environ["PROD_SSH_USER"],
        ssh_private_key=Path(os.environ["SSH_PRIVATE_KEY"]),
        image_tag=os.environ["CI_COMMIT_TAG"],
        compose_template=Path(__file__).resolve().parent / "libson/docker-compose.prod.jsonnet",
        environment_files=load_environment_files(),
    )


def load_environment_files() -> dict[str, Path]:
    """Require the complete protected GitLab File-variable set for rendering."""
    missing_variables = sorted(
        environment.ci_variable for environment in DEPLOYMENT_ENVS if environment.ci_variable not in os.environ
    )
    if missing_variables:
        missing = ", ".join(missing_variables)
        raise RuntimeError(f"missing production environment File variables: {missing}")
    return {
        environment.filename: Path(os.environ[environment.ci_variable])
        for environment in DEPLOYMENT_ENVS
    }


def sync_production_envs() -> None:
    """Upload ignored local env files as protected GitLab File variables."""
    token = TOKEN_FILE.read_text(encoding="utf-8").strip()
    if not token:
        raise RuntimeError(f"missing GitLab API token in {TOKEN_FILE}")
    for environment in DEPLOYMENT_ENVS:
        source = LOCAL_ENV_DIRECTORY / environment.filename
        contents = source.read_bytes()
        validate_environment_file(environment, contents, str(source))
        upsert_file_variable(token, environment.ci_variable, contents.decode("utf-8"))
        print(f"production env sync: {environment.ci_variable}: updated")


def upsert_file_variable(token: str, key: str, value: str) -> None:
    """Update a protected File variable, creating it if needed."""
    fields = {
        "value": value,
        "variable_type": "file",
        "protected": "true",
        "raw": "true",
        "environment_scope": "*",
    }
    try:
        send_variable_request("PUT", f"{VARIABLES_URL}/{key}", token, fields)
    except HTTPError as error:
        if error.code != 404:
            raise RuntimeError(f"failed to update GitLab variable {key}: HTTP {error.code}") from error
        try:
            send_variable_request("POST", VARIABLES_URL, token, {"key": key, **fields})
        except HTTPError as create_error:
            raise RuntimeError(f"failed to create GitLab variable {key}: HTTP {create_error.code}") from create_error


def send_variable_request(method: str, url: str, token: str, fields: dict[str, str]) -> None:
    """Send one form-encoded GitLab API request without exposing secret values."""
    request = Request(
        url,
        data=urlencode(fields).encode("utf-8"),
        headers={"PRIVATE-TOKEN": token, "Content-Type": "application/x-www-form-urlencoded"},
        method=method,
    )
    with urlopen(request, timeout=20):
        pass


def prepare_release_manifest(deployment: Deployment, local_stage_directory: Path) -> None:
    """Validate CI secrets and render them into a private Compose manifest."""
    secret_environments = load_secret_environments(deployment.environment_files)
    secret_input = local_stage_directory / "secret-envs.json"
    secret_input.write_text(json.dumps(secret_environments), encoding="utf-8")
    secret_input.chmod(0o600)
    render_compose_manifest(deployment, secret_input, local_stage_directory / "docker-compose.prod.yml")


def load_secret_environments(environment_files: dict[str, Path]) -> dict[str, dict[str, str]]:
    """Validate and parse protected dotenv files without printing their contents."""
    secret_environments = {}
    for environment in DEPLOYMENT_ENVS:
        source = environment_files[environment.filename]
        contents = source.read_bytes()
        validate_environment_file(environment, contents, str(source))
        secret_environments[environment.service] = parse_dotenv(contents.decode("utf-8"), str(source))
    return secret_environments


def parse_dotenv(contents: str, source: str) -> dict[str, str]:
    """Parse the dotenv subset accepted by the protected production env files."""
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(contents.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ").lstrip()
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not key:
            raise RuntimeError(f"invalid dotenv syntax in {source} at line {line_number}")
        values[key] = parse_dotenv_value(value.strip(), source, line_number)
    return values


def parse_dotenv_value(value: str, source: str, line_number: int) -> str:
    """Decode quoted dotenv values while preserving unquoted secret material."""
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            return json.loads(value)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"invalid quoted dotenv value in {source} at line {line_number}") from error
    return value.split(" #", maxsplit=1)[0].rstrip()


def render_compose_manifest(deployment: Deployment, secret_input: Path, destination: Path) -> None:
    """Invoke Jsonnet without placing secrets in command-line arguments or logs."""
    jsonnet_binary = shutil.which("jsonnet")
    if jsonnet_binary is None:
        raise RuntimeError("jsonnet executable is required to render the production manifest")
    command = [
        jsonnet_binary,
        "--ext-code-file",
        f"secret_envs={secret_input}",
        str(deployment.compose_template),
    ]
    with destination.open("w", encoding="utf-8") as manifest_file:
        completed = subprocess.run(command, stdout=manifest_file, stderr=subprocess.PIPE, text=True, check=False)
    if completed.returncode:
        destination.unlink(missing_ok=True)
        raise RuntimeError(f"failed to render production Compose manifest: {completed.stderr.strip()}")
    destination.chmod(0o600)


def connect_to_production(deployment: Deployment) -> paramiko.SSHClient:
    """Open a host-key-verified SSH connection using the CI deployment key."""
    ssh_client = paramiko.SSHClient()
    ssh_client.load_host_keys(str(Path.home() / ".ssh/known_hosts"))
    ssh_client.set_missing_host_key_policy(paramiko.RejectPolicy())
    ssh_private_key = paramiko.Ed25519Key.from_private_key_file(str(deployment.ssh_private_key))
    ssh_client.connect(
        hostname=deployment.ssh_host,
        username=deployment.ssh_user,
        pkey=ssh_private_key,
        timeout=10,
        auth_timeout=10,
        banner_timeout=10,
        look_for_keys=False,
        allow_agent=False,
    )
    return ssh_client


def stage_release_manifest(ssh_client: paramiko.SSHClient, local_stage_directory: Path) -> str:
    """Upload only the rendered private Compose manifest into a remote stage."""
    remote_stage_directory = execute_remote_command(
        ssh_client, ["mktemp", "-d", f"{REMOTE_STAGE_PREFIX}XXXXXX"]
    ).strip()
    sftp_client = ssh_client.open_sftp()
    try:
        sftp_client.put(
            str(local_stage_directory / "docker-compose.prod.yml"),
            f"{remote_stage_directory}/docker-compose.prod.yml",
        )
    finally:
        sftp_client.close()
    execute_remote_command(ssh_client, ["chmod", "600", f"{remote_stage_directory}/docker-compose.prod.yml"])
    return remote_stage_directory


def apply_staged_release(ssh_client: paramiko.SSHClient, deployment: Deployment, remote_stage_directory: str) -> None:
    """Validate the rendered release, replace the manifest, and start its containers."""
    staged_compose_file = f"{remote_stage_directory}/docker-compose.prod.yml"
    execute_remote_command(
        ssh_client,
        ["env", f"IMAGE_TAG={deployment.image_tag}", "docker", "compose", "-f", staged_compose_file, "config", "--quiet"],
    )
    execute_remote_command(ssh_client, ["mv", "-f", staged_compose_file, f"{REMOTE_DIRECTORY}/docker-compose.prod.yml"])
    execute_remote_command(
        ssh_client,
        [
            "env",
            f"IMAGE_TAG={deployment.image_tag}",
            "docker",
            "compose",
            "-f",
            f"{REMOTE_DIRECTORY}/docker-compose.prod.yml",
            "up",
            "-d",
            "--pull",
            "always",
        ],
    )


def execute_remote_command(ssh_client: paramiko.SSHClient, command: list[str]) -> str:
    """Execute one checked command on the production host and return stdout."""
    _, stdout, stderr = ssh_client.exec_command(shlex.join(command))
    stdout_text = stdout.read().decode()
    stderr_text = stderr.read().decode()
    exit_status = stdout.channel.recv_exit_status()
    if exit_status:
        raise RuntimeError(f"remote command failed ({exit_status}): {stderr_text.strip()}")
    return stdout_text


def main() -> None:
    match sys.argv[1:]:
        case ["sync"]:
            sync_production_envs()
        case ["deploy"]:
            deploy_production(load_deployment())
        case _:
            raise SystemExit("usage: deploy.py {sync|deploy}")


if __name__ == "__main__":
    main()

