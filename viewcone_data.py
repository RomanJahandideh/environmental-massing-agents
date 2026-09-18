"""
Real view-corridor geometry, City of Vancouver Open Data Portal.

Identical fetch/fallback pattern to vancouver-view-corridor-massing:
live API call, falling back to a verified hard-coded copy of the same
record if the network call fails, so every script in this repository
stays runnable offline.
"""

import json
import sys
import urllib.request

VIEWCONE_API = (
    "https://opendata.vancouver.ca/api/records/1.0/search/"
    "?dataset=view-cones&q=view_cone_name:%22Creekside%20Park%22&rows=2"
)


def fetch_view_cone(view_number="J1"):
    fallback = {
        "view_cone_name": "Creekside Park",
        "view_number": "J1",
        "description": "View of Lions from Creekside Park",
        "polygon_lonlat": [
            (-123.10297367663784, 49.27516516517493),
            (-123.10437817024287, 49.29349287256195),
            (-123.09618436291586, 49.29305285529873),
        ],
    }
    try:
        with urllib.request.urlopen(VIEWCONE_API, timeout=8) as resp:
            data = json.load(resp)
        for rec in data.get("records", []):
            f = rec["fields"]
            if f.get("view_number") == view_number:
                coords = f["geom"]["coordinates"][0]
                poly = [(c[0], c[1]) for c in coords[:-1]]
                return {
                    "view_cone_name": f["view_cone_name"],
                    "view_number": f["view_number"],
                    "description": f["description"],
                    "polygon_lonlat": poly,
                }
    except Exception as e:
        # stderr, not stdout: under the MCP stdio transport, stdout is a
        # pure JSON-RPC channel, any stray print() there corrupts the
        # protocol stream. Caught by actually running the real stdio
        # subprocess transport in test_orchestrator.py, not the faster
        # in-memory transport used in test_mcp_server.py.
        print("Live fetch failed (%s), using verified fallback copy of the same record." % e, file=sys.stderr)
    return fallback
