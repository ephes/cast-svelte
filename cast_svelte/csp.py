"""The hash of the theme's one inline script, for a Content-Security-Policy.

``base.html`` applies a saved light or dark choice before the first paint. That
script has to be inline. A site with a policy adds its hash to ``script-src``::

    from cast_svelte.csp import COLOR_SCHEME_SCRIPT_HASH

    SECURE_CSP = {"script-src": [CSP.SELF, COLOR_SCHEME_SCRIPT_HASH], ...}

A site that renders nonces (``csp_nonce`` in the template context) needs no hash.
"""

import base64
import hashlib
from pathlib import Path

COLOR_SCHEME_SCRIPT = Path(__file__).parent / "templates" / "cast" / "svelte" / "_color_scheme.js"

_digest = hashlib.sha256(COLOR_SCHEME_SCRIPT.read_bytes()).digest()
COLOR_SCHEME_SCRIPT_HASH = f"'sha256-{base64.b64encode(_digest).decode()}'"
