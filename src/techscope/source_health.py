"""Public diagnostic codes without leaking request URLs, credentials or stack traces."""
import re
from copy import deepcopy

def public_source_status(status):
    public=deepcopy(status)
    for row in public.get("sources", []):
        error=str(row.pop("error",None) or "").lower()
        if row.get("status")=="unconfigured":
            code="access_required"
        elif row.get("status")!="error":
            code=None
        elif re.search(r"\b(?:401|403)\b",error):
            code="access_restricted"
        elif any(x in error for x in ("timed out","timeout","readtimeout","connecttimeout")):
            code="timeout"
        elif re.search(r"\b50[0-9]\b",error):
            code="upstream_error"
        elif re.search(r"\b429\b",error):
            code="rate_limited"
        else:
            code="capture_failed"
        row["diagnostic_code"]=code
    return public
