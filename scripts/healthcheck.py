"""Container liveness probe, requiring no credentials or inference."""

import os
from urllib.request import urlopen

with urlopen(
    "http://127.0.0.1:" + os.getenv("PORT", "8501") + "/_stcore/health", timeout=5
) as response:
    if response.status != 200:
        raise SystemExit(1)
