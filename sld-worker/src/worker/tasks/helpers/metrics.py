# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import functools
import logging
import sys
from datetime import datetime

# Log set
root = logging.getLogger()
root.setLevel(logging.INFO)

handler = logging.StreamHandler(sys.stdout)
handler.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
handler.setFormatter(formatter)
root.addHandler(handler)


def push_metric():
    def metric_time(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = datetime.now()
            data = func(*args, **kwargs)
            end_time = datetime.now()
            delta_time = end_time - start_time
            try:
                logging.info(f"Task {func.__name__} duration: {delta_time}")
                return data
            except Exception as err:
                logging.error(err)

        return wrapper

    return metric_time
