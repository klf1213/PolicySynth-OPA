# src/lambdas/scp_pipeline/validate.py
import os
import json
import subprocess
import traceback
from typing import Any, Dict

from .common.aws import s3_get
from .common.opa_validator import validate_bundle

BUCKET = os.environ.get("ARTIFACT_BUCKET", "<no-bucket-set>")

# ---------- Safe debug dump (won't throw if /opt or /opt/bin missing) ----------
def _debug_opt_contents():
    try:
        print("DEBUG: CWD =", os.getcwd())
    except Exception as _:
        print("DEBUG: CWD unknown")
    try:
        env_keys = sorted([k for k in os.environ.keys()])
        print("DEBUG: ENV keys (sample):", env_keys[:40])
    except Exception as e:
        print("DEBUG: failed to read env keys:", e)

    for p in ["/opt", "/opt/bin"]:
        try:
            exists = os.path.exists(p)
            print(f"DEBUG: {p} exists? {exists}")
            if exists:
                try:
                    listing = os.listdir(p)
                    print(f"DEBUG: {p} listing (len={len(listing)}):", listing)
                except Exception as le:
                    print(f"DEBUG: list {p} FAILED ->", repr(le))
        except Exception as e:
            print(f"DEBUG: check {p} error ->", repr(e))

    # If opa exists, try running a quick version check (safe: catches exceptions)
    opa_path = "/opt/bin/opa"
    if os.path.exists(opa_path):
        try:
            proc = subprocess.run([opa_path, "version"],
                                  capture_output=True, text=True, timeout=6)
            print("DEBUG: opa stdout:", proc.stdout.strip())
            print("DEBUG: opa stderr:", proc.stderr.strip())
            print("DEBUG: opa returncode:", proc.returncode)
        except Exception as e:
            print("DEBUG: opa run failed:", repr(e))
    else:
        print("DEBUG: opa not present at /opt/bin/opa")
# run debug at import time once (safe)
_debug_opt_contents()
# ------------------------------------------------------------------------------


def lambda_handler(event: Dict[str, Any], _ctx):
    """Validate step: expects event.generated.bundle_key (or generated absent -> uses event)"""
    try:
        g = event.get("generated") or event
        key = g.get("bundle_key")
        if not key:
            return {"ok": False, "error": "no bundle_key", "event_sample": event if isinstance(event, dict) else str(type(event))}
        # fetch bundle from s3
        bundle = s3_get(BUCKET, key)
        # call validator (this may call opa internally)
        report = validate_bundle(bundle)
        return {"ok": report.get("ok", False), "report": report, "bundle_key": key}
    except Exception as e:
        tb = traceback.format_exc()
        print("ERROR: validate lambda exception:", tb)
        return {"ok": False, "error": str(e), "traceback": tb}