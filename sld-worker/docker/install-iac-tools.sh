#!/bin/sh
# Install the pinned IaC CLIs into $1 (bin dir) and the AWS CLI into $2.
# Every download is checked against the checksum file its project publishes.
# Stacks pin their own tool version; the worker downloads that one at run time.
# These are the image defaults, on PATH for hooks, scripts and debugging.
set -eu
BIN="$1"
AWS_ROOT="$2"
WORK="$(mktemp -d)"
cd "$WORK"

verify() { # verify <file> <sums file>; fails when the file is not listed
  awk -v f="$1" '$2 == f || $2 == "*" f { print $1 "  " f }' "$2" | sha256sum -c -
}

fetch() { curl -fsSL --retry 3 -o "$1" "$2"; }

GH=https://github.com
TF="https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}"
fetch "terraform_${TERRAFORM_VERSION}_linux_amd64.zip" "$TF/terraform_${TERRAFORM_VERSION}_linux_amd64.zip"
fetch tf.sums "$TF/terraform_${TERRAFORM_VERSION}_SHA256SUMS"
verify "terraform_${TERRAFORM_VERSION}_linux_amd64.zip" tf.sums
unzip -q -o "terraform_${TERRAFORM_VERSION}_linux_amd64.zip" terraform -d "$BIN"

TOFU="$GH/opentofu/opentofu/releases/download/v${TOFU_VERSION}"
fetch "tofu_${TOFU_VERSION}_linux_amd64.zip" "$TOFU/tofu_${TOFU_VERSION}_linux_amd64.zip"
fetch tofu.sums "$TOFU/tofu_${TOFU_VERSION}_SHA256SUMS"
verify "tofu_${TOFU_VERSION}_linux_amd64.zip" tofu.sums
unzip -q -o "tofu_${TOFU_VERSION}_linux_amd64.zip" tofu -d "$BIN"

TG="$GH/gruntwork-io/terragrunt/releases/download/v${TERRAGRUNT_VERSION}"
fetch terragrunt_linux_amd64 "$TG/terragrunt_linux_amd64"
fetch tg.sums "$TG/SHA256SUMS"
verify terragrunt_linux_amd64 tg.sums
install -m 0755 terragrunt_linux_amd64 "$BIN/terragrunt"

PU="$GH/pulumi/pulumi/releases/download/v${PULUMI_VERSION}"
fetch "pulumi-v${PULUMI_VERSION}-linux-x64.tar.gz" "$PU/pulumi-v${PULUMI_VERSION}-linux-x64.tar.gz"
fetch pulumi.sums "$PU/pulumi-${PULUMI_VERSION}-checksums.txt"
verify "pulumi-v${PULUMI_VERSION}-linux-x64.tar.gz" pulumi.sums
tar -xzf "pulumi-v${PULUMI_VERSION}-linux-x64.tar.gz" --strip-components=1 -C "$BIN"

HELM="https://get.helm.sh/helm-v${HELM_VERSION}-linux-amd64.tar.gz"
fetch "helm-v${HELM_VERSION}-linux-amd64.tar.gz" "$HELM"
fetch helm.sums "$HELM.sha256sum"
verify "helm-v${HELM_VERSION}-linux-amd64.tar.gz" helm.sums
tar -xzf "helm-v${HELM_VERSION}-linux-amd64.tar.gz" --strip-components=1 -C "$BIN" linux-amd64/helm

# kubectl publishes the bare hash; kustomize is built into it.
KC="https://dl.k8s.io/release/v${KUBECTL_VERSION}/bin/linux/amd64/kubectl"
fetch kubectl "$KC"
echo "$(curl -fsSL --retry 3 "$KC.sha256")  kubectl" | sha256sum -c -
install -m 0755 kubectl "$BIN/kubectl"

# Plan costs against the operator's own price API (src/worker/infracost.py).
IC="$GH/infracost/infracost/releases/download/v${INFRACOST_VERSION}"
fetch infracost-linux-amd64.tar.gz "$IC/infracost-linux-amd64.tar.gz"
fetch infracost.sums "$IC/infracost-linux-amd64.tar.gz.sha256"
verify infracost-linux-amd64.tar.gz infracost.sums
tar -xzf infracost-linux-amd64.tar.gz infracost-linux-amd64
install -m 0755 infracost-linux-amd64 "$BIN/infracost"

# AWS CLI v2 publishes a PGP signature, not a checksum file; TLS is verified.
fetch awscli.zip "https://awscli.amazonaws.com/awscli-exe-linux-x86_64-${AWSCLI_VERSION}.zip"
unzip -q awscli.zip
./aws/install --install-dir "$AWS_ROOT" --bin-dir "$BIN"

cd / && rm -rf "$WORK"
