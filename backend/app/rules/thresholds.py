"""every number the rules engine uses lives here"""

SEVERITY_ORDER = ["info", "low", "moderate", "high", "extreme"]

# forecast high for today, F
TEMP_HIGH_F = 100
TEMP_MODERATE_F = 90
TEMP_LOW_F = 85

# epa aqi category tops: (max aqi, severity). above the last one is extreme
AQI_LEVELS = [(50, "info"), (100, "low"), (150, "moderate"), (200, "high")]

# king tides, ft above MLLW. the bay runs ~0.3-0.4 ft higher than la jolla so it gets its own number.
# with these, la jolla flags 6 days in the next year and the bay 10, both include the dec 23-25 king tides (checked with probe_noaa.py, dec 2026)
KING_TIDE_FT_BY_STATION = {"9410230": 7.0, "9410170": 7.3}
KING_TIDE_FT_DEFAULT = 7.0
TIDEPOOL_LOW_FT = -1.0

# beach water
BEACH_RADIUS_KM = 3.0  # county sites this close to a place count for it
BEACH_STALE_DAYS = 7

# wind advisory gets bumped to high if the text mentions gusts this strong (high wind warning level)
WIND_GUST_HIGH_MPH = 58

# nws event name -> severity. unknown events default to moderate and get logged.
NWS_EVENT_SEVERITY = {
    # extreme
    "Excessive Heat Warning": "extreme",
    "Extreme Heat Warning": "extreme",
    "Flash Flood Warning": "extreme",
    "Fire Warning": "extreme",
    "Evacuation Immediate": "extreme",
    "Tsunami Warning": "extreme",
    "Extreme Wind Warning": "extreme",
    "Shelter In Place Warning": "extreme",
    "Civil Danger Warning": "extreme",
    "Hazardous Materials Warning": "extreme",
    "Earthquake Warning": "extreme",
    "Nuclear Power Plant Warning": "extreme",
    "Radiological Hazard Warning": "extreme",
    # high
    "Heat Advisory": "high",
    "Red Flag Warning": "high",
    "High Surf Warning": "high",
    "Flood Warning": "high",
    "Rip Current Statement": "high",
    "High Wind Warning": "high",
    "Coastal Flood Warning": "high",
    "Tsunami Advisory": "high",
    "Dust Storm Warning": "high",
    "Civil Emergency Message": "high",
    "Local Area Emergency": "high",
    "Child Abduction Emergency": "high",
    "Law Enforcement Warning": "high",
    # moderate
    "Flood Advisory": "moderate",
    "Flood Watch": "moderate",
    "Flash Flood Watch": "moderate",
    "Fire Weather Watch": "moderate",
    "High Surf Advisory": "moderate",
    "Beach Hazards Statement": "moderate",
    "Heat Watch": "moderate",
    "Excessive Heat Watch": "moderate",
    "Extreme Heat Watch": "moderate",
    "Wind Advisory": "moderate",
    "High Wind Watch": "moderate",
    "Coastal Flood Advisory": "moderate",
    "Coastal Flood Watch": "moderate",
    "Air Quality Alert": "moderate",
    "Freeze Warning": "moderate",
    "Hard Freeze Warning": "moderate",
    "Blowing Dust Advisory": "moderate",
    "Tsunami Watch": "moderate",
    "911 Telephone Outage Emergency": "moderate",
    "Blue Alert": "moderate",
    # low / info
    "Dense Fog Advisory": "low",
    "Frost Advisory": "low",
    "Freeze Watch": "low",
    "Cold Weather Advisory": "low",
    "Small Craft Advisory": "low",
    "Gale Warning": "low",
    "Special Weather Statement": "low",
    "Air Stagnation Advisory": "low",
    "Hazardous Weather Outlook": "info",
    "Short Term Forecast": "info",
}

# nws's own severity field, we take whichever is worse
NWS_SEVERITY_FIELD = {"Extreme": "extreme", "Severe": "high", "Moderate": "moderate", "Minor": "low"}

MAX_ITEMS = 5
