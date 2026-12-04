"""ASGI entry point for deployment of the read-only regulatory MCP."""
import os
from mcp.server.transport_security import TransportSecuritySettings
from .server import mcp
from starlette.responses import JSONResponse

def configured_hosts():
    hosts = {"localhost", "127.0.0.1"}
    for key in ("MCP_PUBLIC_HOST", "VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        host = os.getenv(key, "").strip().lower()
        if host:
            if not all(c.isalnum() or c in ".-" for c in host):
                raise ValueError("Configure an exact hostname, without scheme or path")
            hosts.add(host)
    return sorted(hosts | {h + ":*" for h in hosts})

@mcp.custom_route("/health", methods=["GET"])
async def health(request):
    return JSONResponse({"service": "Chile Regulatory Intelligence", "status": "ok",
                         "transport": "streamable-http", "read_only": True,
                         "note": "Liveness only; does not certify upstream freshness."},
                        headers={"Cache-Control": "no-store"})

app = mcp.streamable_http_app(
    stateless_http=True, json_response=True,
    transport_security=TransportSecuritySettings(
        allowed_hosts=configured_hosts(), allowed_origins=[]
    )
)
