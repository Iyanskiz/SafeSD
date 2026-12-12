"""probe beach water quality.

county (live): the sdbeachinfo site is an outsystems app, no public api. the page
loads its data from json "screenservices" endpoints, so i call those the same way
the page does. each call needs the module version (from moduleinfo) and an
api version token that's baked into the page's js, so i pull those fresh every run.

state (fallback): data.ca.gov beach postings dataset, but it lags months behind.

run: python scripts/probe_beach.py"""
import re
from collections import Counter

from _common import client, fail, save

SITE = "https://cosdapps.sandiegocounty.gov/sdbeachinfo"
BLOCK = "CoSD_Beach_Water_CW/MainFlow/HomeBlockNew"
# public anonymous csrf token outsystems uses for every non logged in app
CSRF = "T6C+9iB49TLra4jEsMeSckDMNhQ="
# EventTypeIdentifier values, checked against the counts endpoints
EVENT_TYPES = {1: "advisory", 2: "closure", 3: "warning"}

CKAN = "https://data.ca.gov/api/3/action/datastore_search"
POSTINGS_RESOURCE = "d5cd6a23-829c-426d-a63e-689a55a3db9c"


class County:
    def __init__(self, c):
        self.c = c
        self.module_version = c.get(f"{SITE}/moduleservices/moduleinfo").json()["manifest"]["versionToken"]
        js = c.get(f"{SITE}/scripts/CoSD_Beach_Water_CW.MainFlow.HomeBlockNew.mvc.js").text
        self.tokens = dict(re.findall(rf'"screenservices/{BLOCK}/(\w+)", "([^"]+)"', js))

    def call(self, action, inputs=None):
        body = {"versionInfo": {"moduleVersion": self.module_version, "apiVersion": self.tokens[action]},
                "viewName": "MainFlow.Home"}
        # data actions + aggregates want screenData, aggregates also want paging. server actions just take inputs
        if action.startswith(("DataAction", "ScreenDataSet")):
            body["screenData"] = {"variables": {}}
        if action.startswith("ScreenDataSet"):
            body["inputParameters"] = {"StartIndex": 0, "MaxRecords": 1000}
        elif inputs is not None:
            body["inputParameters"] = inputs
        r = self.c.post(f"{SITE}/screenservices/{BLOCK}/{action}", json=body, headers={"X-CSRFToken": CSRF})
        r.raise_for_status()
        out = r.json()
        if out.get("exception"):
            raise RuntimeError(out["exception"]["message"])
        if out["versionInfo"].get("hasApiVersionChanged"):
            raise RuntimeError(f"{action}: api version changed, county updated their app")
        return out["data"]


def probe_county(c):
    print("County DEH (sdbeachinfo)")
    county = County(c)
    print(f"  module version {county.module_version}, found {len(county.tokens)} endpoints")

    last_update = county.call("DataActionGetLastDateTime")["LastUpdate"]
    print(f"  county last update {last_update}")

    counts = {k: int(county.call(f"ScreenDataSetGet{k}")["List"]["List"][0]["Count"])
              for k in ("Closures", "AdvisoriesCount", "Warnings")}
    print(f"  counts {counts}")

    sites = []
    for region, action in [("North", "ScreenDataSetGetRegionsNort"), ("Central", "ScreenDataSetGetRegionsCentral"),
                           ("South", "ScreenDataSetGetRegionsSouth")]:
        for row in county.call(action)["List"]["List"]:
            s = row["Site"]
            sites.append({"id": s["Id"], "name": s["LocationName"], "region": region,
                          "lat": float(s["Latitude"]), "lon": float(s["Longitude"])})
    print(f"  {len(sites)} monitoring sites")

    by_coord = {(round(s["lat"], 4), round(s["lon"], 4)): s for s in sites}
    statuses = []
    for type_id, status in EVENT_TYPES.items():
        points = county.call("ActionGetSitesByTypeNotification", {"EventTypeIdentifier": type_id})["Out1"]["List"]
        for p in points:
            site = by_coord.get((round(float(p["Latitude"]), 4), round(float(p["Longitude"]), 4)))
            statuses.append({"status": status, "lat": float(p["Latitude"]), "lon": float(p["Longitude"]),
                             "site_id": site["id"] if site else None, "name": site["name"] if site else None})

    got = Counter(s["status"] for s in statuses)
    for s in statuses:
        print(f"  {s['status']:9} {s['name']}")
    if (got["closure"], got["advisory"], got["warning"]) != (counts["Closures"], counts["AdvisoriesCount"], counts["Warnings"]):
        fail(f"status lists {dict(got)} don't match counts {counts}, event type ids may have changed")
    unmatched = [s for s in statuses if not s["name"]]
    if unmatched:
        fail(f"{len(unmatched)} statuses didn't match a site by coords")

    save("county_beach_sites.json", sites)
    save("county_beach_status.json", {"last_update": last_update, "counts": counts, "statuses": statuses})


def probe_state(c):
    print("data.ca.gov beach postings (state)")
    r = c.get(CKAN, params={"resource_id": POSTINGS_RESOURCE, "filters": '{"CountyName":"San Diego"}',
                            "sort": "DateofAdvisory desc", "limit": 25})
    r.raise_for_status()
    res = r.json()["result"]
    recs = res["records"]
    print(f"  {res['total']} san diego records, newest {recs[0]['DateofAdvisory'] if recs else 'none'}")
    for x in recs[:5]:
        print(f"  {x['DateofAdvisory']} {x['AdvisoryType']:8} {x['Beach_Name']} ({x['AdvisoryCause']})")
    save("state_beach_postings_sd.json", res)


def main():
    with client() as c:
        for fn in (probe_county, probe_state):
            try:
                fn(c)
            except Exception as e:
                fail(f"{fn.__name__}: {e!r}")


if __name__ == "__main__":
    main()
