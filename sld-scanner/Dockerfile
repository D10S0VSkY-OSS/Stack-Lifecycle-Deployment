FROM python:3.12-slim

WORKDIR /app

# git: clone stack repos for static IaC scans.
# The alternative IaC scanner is not bundled: there is no checksum to verify its
# download against. Install it in a derived image; the worker finds it at runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Scanners + the worker's runtime deps:
# - live cloud-account scans (pulls boto3/azure/gcp SDKs)
# - static IaC scanning (the default scanner)
RUN pip install --no-cache-dir \
    "prowler" \
    "checkov" \
    "celery==5.6.3" \
    "SQLAlchemy==2.0.50" \
    "psycopg[binary]>=3.2" \
    "cryptography==50.0.0" \
    "redis==8.0.0"

# The policy engine with its GCP and Azure plugins: governance and cost policies. In its own virtualenv: c7n-azure pins azure-mgmt-* versions that
# clash with the account scanner's, and one shared environment breaks its Azure
# scans. Only the CLI is linked onto PATH; the worker's python stays untouched.
RUN python -m venv /opt/c7n \
    && /opt/c7n/bin/pip install --no-cache-dir "c7n>=0.9.40" "c7n-gcp" "c7n-azure" \
    && ln -s /opt/c7n/bin/custodian /usr/local/bin/custodian

# Polaris: Kubernetes security audit through the API only (read-only; nothing is installed
# in the cluster). Pinned release and checksum: the build fails if the file changes.
ADD --checksum=sha256:ff861fcadb56563dbe7524835384bb4c5813c913ffa3fbe081e4fd1b6037fe81 \
    https://github.com/FairwindsOps/polaris/releases/download/v10.2.7/polaris_10.2.7_linux_amd64.tar.gz \
    /tmp/polaris.tar.gz
RUN tar -xzf /tmp/polaris.tar.gz -C /usr/local/bin polaris && rm /tmp/polaris.tar.gz \
    && polaris version

COPY worker.py /app/worker.py

RUN useradd --uid 10000 --create-home sld
USER sld

CMD ["celery", "-A", "worker.celery_app", "worker", "-Q", "scans", "-l", "info", "--concurrency", "1"]
