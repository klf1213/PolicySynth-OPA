# src/lambdas/scp_pipeline/common/policy_generator.py
import io
import json
import tarfile
import time
from typing import List, Dict, Any


def _rego_from_scp(scp: Dict[str, Any]) -> str:
    """
    Generate a Rego policy from a single SCP record.
    The generated policy looks like:

    package scp.v1

    deny contains reason if {
      some i
      stmt := statements[i]
      stmt.Effect == "Deny"

      some p in stmt.Actions
      glob.match(p, [], input.action)

      reason := stmt
    }

    statements := [...]
    """
    statements = scp["content"].get("Statement", [])

    lines = [
        "package scp.v1",
        "",
        f"# Auto-generated from {scp['name']}",
        "",
        "# deny is a set rule; use contains + if",
        "deny contains reason if {",
        "  some i",
        "  stmt := statements[i]",
        "  stmt.Effect == \"Deny\"",
        "",
        "  # find a pattern in this statement's Actions that matches input.action",
        "  some p in stmt.Action",
        "  glob.match(p, [], input.action)",
        "",
        "  reason := stmt",
        "}",
        "",
        "# statements comes from the original SCP JSON",
        f"statements := {json.dumps(statements)}",
        "",
    ]

    return "\n".join(lines)


def make_bundle(scps: List[Dict[str, Any]]):
    meta = {
        "source": "AWS Organizations SCP",
        "count": len(scps),
        "generated_at": int(time.time()),
    }

    buf = io.BytesIO()
    with tarfile.open(mode="w:gz", fileobj=buf) as tar:
        # metadata
        _add_bytes(tar, json.dumps(meta, indent=2).encode(), "data/metadata.json")

        # each SCP becomes a .rego policy file
        for scp in scps:
            rego = _rego_from_scp(scp).encode()
            name = scp["name"].replace(" ", "_").replace("/", "_").lower()
            _add_bytes(tar, rego, f"policy/{name}.rego")

    return buf.getvalue(), meta


def _add_bytes(tar: tarfile.TarFile, content: bytes, path: str):
    info = tarfile.TarInfo(path)
    info.size = len(content)
    tar.addfile(info, io.BytesIO(content))