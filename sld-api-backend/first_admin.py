# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Creates the first administrator of a new install, from inside the API container:

python first_admin.py     # asks for the password, so it stays out of the shell history
"""

import getpass
import json
import sys
import urllib.error
import urllib.request

from src.identity.infrastructure.setup_code import setup_code

URL = "http://localhost:8000/api/v2/setup"


def main() -> int:
    password = getpass.getpass("Password for the new administrator: ")
    if password != getpass.getpass("Repeat it: "):
        print("The passwords do not match.", file=sys.stderr)
        return 1
    request = urllib.request.Request(
        URL,
        data=json.dumps({"password": password, "code": setup_code()}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print(f"Created. Sign in as: {json.load(response)['username']}")
    except urllib.error.HTTPError as error:
        print(f"Refused: {json.load(error).get('detail', error.reason)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
