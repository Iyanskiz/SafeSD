"""pre-written briefing lines in english and spanish. high/extreme lines always come from here, never the llm.
spanish still needs a check from a native speaker before the demo."""
import re
from datetime import datetime

from app.models import Hazard, Place
from app.rules import engine
from app.timefmt import date_text, span_text, time_text

TEMPLATES: dict[str, dict[str, str]] = {
    "HEAT_ALERT_STAY_COOL": {
        "en": "{event}{span}. Stay out of the midday sun, drink water, and check on older neighbors.",
        "es": "{event}{span}. Evite el sol del mediodía, tome agua y pregunte cómo están sus vecinos mayores."},
    "HEAT_AVOID_MIDDAY": {
        "en": "Hot today, up to {value}°F around {time}. Avoid hard activity from 11 AM to 4 PM and drink water.",
        "es": "Hace calor hoy, hasta {value}°F cerca de {time}. Evite actividad intensa de 11 a. m. a 4 p. m. y tome agua."},
    "HEAT_PET_PAVEMENT": {
        "en": "Up to {value}°F today. Pavement gets hot, so walk your dog early or late.",
        "es": "Hasta {value}°F hoy. El pavimento se calienta, pasee a su perro temprano o tarde."},
    "HEAT_SENSITIVE_STAY_COOL": {
        "en": "Warm today, up to {value}°F. Take breaks in the shade and drink water.",
        "es": "Día cálido, hasta {value}°F. Descanse en la sombra y tome agua."},
    "AQI_SENSITIVE_LIMIT_OUTDOOR": {
        "en": "Air quality is {category} (AQI {value}). If you have asthma or heart or lung problems, take it easier outside.",
        "es": "La calidad del aire es {category} (AQI {value}). Si tiene asma o problemas del corazón o los pulmones, tómelo con calma afuera."},
    "AQI_EVERYONE_LIMIT_OUTDOOR": {
        "en": "Air quality is {category} (AQI {value}). Everyone should cut back on time and hard exercise outside.",
        "es": "La calidad del aire es {category} (AQI {value}). Todos deben limitar el tiempo y el ejercicio intenso al aire libre."},
    "BEACH_CLOSED_NO_SWIM": {
        "en": "Beach closed at {sites} because of polluted water. Stay out of the water, including surfing and dogs.",
        "es": "Playa cerrada en {sites} por agua contaminada. No entre al agua, tampoco a surfear ni con perros."},
    "BEACH_WARNING_AVOID_WATER": {
        "en": "Water quality warning at {sites}. Bacteria are above state limits, so avoid swimming there.",
        "es": "Advertencia de calidad del agua en {sites}. Las bacterias superan el límite estatal, evite nadar ahí."},
    "BEACH_ADVISORY_AVOID_WATER": {
        "en": "Water quality advisory at {sites}. Avoid contact with the water there.",
        "es": "Aviso de calidad del agua en {sites}. Evite el contacto con el agua ahí."},
    "BEACH_LAST_TESTED": {
        "en": "Beach water info near {place} is old (last County update {date}). Check the County site before swimming.",
        "es": "La información del agua cerca de {place} es vieja (última actualización del Condado: {date}). Revise el sitio del Condado antes de nadar."},
    "BEACH_OPEN_OK": {
        "en": "No beach closures or advisories near {place} right now (County data from {date}).",
        "es": "No hay cierres ni avisos de playa cerca de {place} ahora (datos del Condado del {date})."},
    "KING_TIDE_LOW_STREETS": {
        "en": "Very high tide of {value} ft around {time}. Low streets and beach paths may flood.",
        "es": "Marea muy alta de {value} pies cerca de {time}. Calles bajas y caminos de playa pueden inundarse."},
    "TIDEPOOL_LOW_TIDE": {
        "en": "Very low tide of {value} ft at {time}, good for tide pooling. Keep an eye on the waves.",
        "es": "Marea muy baja de {value} pies a {time}, buena para ver pozas de marea. Esté atento a las olas."},
    "RIP_CURRENT_SWIM_NEAR_LIFEGUARD": {
        "en": "{event}{span}. Strong rip currents, only swim near a lifeguard.",
        "es": "{event}{span}. Corrientes de resaca fuertes, nade solo cerca de un salvavidas."},
    "HIGH_SURF_STAY_OFF_ROCKS": {
        "en": "{event}{span}. Big waves, stay off rocks and jetties.",
        "es": "{event}{span}. Olas grandes, aléjese de rocas y escolleras."},
    "BEACH_HAZARDS_CAUTION": {
        "en": "{event}{span}. Rough water and rip currents, swim near a lifeguard.",
        "es": "{event}{span}. Agua agitada y corrientes de resaca, nade cerca de un salvavidas."},
    "FLASH_FLOOD_AVOID_CANYONS": {
        "en": "{event}{span}. Stay out of canyons, creeks and flooded roads.",
        "es": "{event}{span}. Aléjese de cañones, arroyos y calles inundadas."},
    "FLOOD_TURN_AROUND": {
        "en": "{event}{span}. Never drive or walk through flooded roads.",
        "es": "{event}{span}. Nunca maneje ni camine por calles inundadas."},
    "COASTAL_FLOOD_LOW_AREAS": {
        "en": "{event}{span}. Low areas near the coast may flood.",
        "es": "{event}{span}. Las zonas bajas cerca de la costa pueden inundarse."},
    "RED_FLAG_NO_SPARKS": {
        "en": "{event}{span}. High fire danger. Avoid anything that can spark, like mowing or campfires.",
        "es": "{event}{span}. Peligro alto de incendio. Evite todo lo que haga chispas, como podar o hacer fogatas."},
    "WILDFIRE_NEARBY": {
        "en": "{name} Fire is burning about {dist_mi} miles away ({acres} acres, {contained}% contained). Watch AlertSanDiego and be ready to leave if told.",
        "es": "El incendio {name} está a unas {dist_mi} millas ({acres} acres, {contained}% contenido). Siga AlertSanDiego y esté listo para salir si se lo indican."},
    "QUAKE_RECENT": {
        "en": "Magnitude {mag} earthquake {where} at {time}. Check for damage and expect aftershocks.",
        "es": "Sismo de magnitud {mag} {where} a las {time}. Revise si hay daños y espere réplicas."},
    "TSUNAMI_MOVE_INLAND": {
        "en": "{event}{span}. Leave the beach and low areas now and go inland or uphill.",
        "es": "{event}{span}. Salga de la playa y zonas bajas ahora y vaya tierra adentro o a lo alto."},
    "TSUNAMI_STAY_OFF_BEACH": {
        "en": "{event}{span}. Stay out of the water and off the beach until it ends.",
        "es": "{event}{span}. No entre al agua ni a la playa hasta que termine."},
    "WIND_SECURE_ITEMS": {
        "en": "{event}{span}. Strong gusty winds, secure loose items and watch for falling branches.",
        "es": "{event}{span}. Vientos fuertes, asegure objetos sueltos y cuidado con ramas que caen."},
    "EVACUATION_FOLLOW_ORDERS": {
        "en": "{event}{span}. Follow orders from officials and AlertSanDiego right away. Call 911 in an emergency.",
        "es": "{event}{span}. Siga de inmediato las órdenes de las autoridades y AlertSanDiego. En una emergencia llame al 911."},
    "OFFICIAL_ALERT": {
        "en": "{event}{span}. Tap for the official details.",
        "es": "{event}{span}. Toque para ver los detalles oficiales."},
    "DATA_GAP": {
        "en": "We couldn't get current data on {missing}. Check the official sources before you go.",
        "es": "No pudimos obtener datos actuales sobre {missing}. Revise las fuentes oficiales antes de salir."},
    "ALL_CLEAR": {
        "en": "Nothing to worry about in {place} right now. Enjoy your day.",
        "es": "Nada de qué preocuparse en {place} por ahora. Disfrute su día."},
}

HEADLINES = {
    "green": {"en": "Looks like a good day in {place}.", "es": "Parece un buen día en {place}."},
    "yellow": {"en": "Mostly fine in {place}, with a few things to know.",
               "es": "Todo bien en {place} en general, con algunas cosas a tener en cuenta."},
    "red": {"en": "{top} in {place} today.", "es": "{top} en {place} hoy."},
}

HEADLINE_GAP = {"en": "We can't confirm conditions in {place} right now.",
                "es": "No podemos confirmar las condiciones en {place} en este momento."}

MISSING = {
    "nws_alerts": {"en": "weather alerts", "es": "alertas del tiempo"},
    "nws_forecast": {"en": "the forecast", "es": "el pronóstico"},
    "air": {"en": "air quality", "es": "la calidad del aire"},
    "beach": {"en": "beach water", "es": "el agua de las playas"},
}


def missing_text(h: Hazard, lang: str) -> str:
    return ", ".join(MISSING[m][lang] for m in h.details.get("missing", []))


SHORT = {
    "BEACH_CLOSED_NO_SWIM": {"en": "beach closed", "es": "playa cerrada"},
    "AQI_EVERYONE_LIMIT_OUTDOOR": {"en": "unhealthy air", "es": "aire dañino"},
    "HEAT_AVOID_MIDDAY": {"en": "extreme heat", "es": "calor extremo"},
    "HEAT_PET_PAVEMENT": {"en": "extreme heat", "es": "calor extremo"},
    "WILDFIRE_NEARBY": {"en": "a wildfire nearby", "es": "un incendio cerca"},
    "QUAKE_RECENT": {"en": "a recent earthquake", "es": "un sismo reciente"},
}

DISCLAIMER = {
    "en": "{app} does not replace official alerts. Follow AlertSanDiego and evacuation orders. In an emergency call 911.",
    "es": "{app} no reemplaza las alertas oficiales. Siga AlertSanDiego y las órdenes de evacuación. En una emergencia llame al 911.",
}

AQI_CATEGORY = {
    "good": {"en": "good", "es": "buena"},
    "moderate": {"en": "moderate", "es": "moderada"},
    "usg": {"en": "unhealthy for sensitive groups", "es": "dañina para grupos sensibles"},
    "unhealthy": {"en": "unhealthy", "es": "dañina"},
    "very_unhealthy": {"en": "very unhealthy", "es": "muy dañina"},
    "hazardous": {"en": "hazardous", "es": "peligrosa"},
}

EVENT_ES = {
    "Heat Advisory": "Aviso de calor", "Excessive Heat Warning": "Advertencia de calor excesivo",
    "Extreme Heat Warning": "Advertencia de calor extremo", "Excessive Heat Watch": "Vigilancia de calor excesivo",
    "Extreme Heat Watch": "Vigilancia de calor extremo", "Heat Watch": "Vigilancia de calor",
    "Wind Advisory": "Aviso de viento", "High Wind Warning": "Advertencia de vientos fuertes",
    "High Wind Watch": "Vigilancia de vientos fuertes", "Red Flag Warning": "Advertencia de bandera roja",
    "Fire Weather Watch": "Vigilancia de tiempo de incendio", "Flash Flood Warning": "Advertencia de inundación repentina",
    "Flash Flood Watch": "Vigilancia de inundación repentina", "Flood Warning": "Advertencia de inundación",
    "Flood Advisory": "Aviso de inundación", "Flood Watch": "Vigilancia de inundación",
    "Coastal Flood Advisory": "Aviso de inundación costera", "High Surf Advisory": "Aviso de oleaje alto",
    "High Surf Warning": "Advertencia de oleaje alto", "Rip Current Statement": "Aviso de corrientes de resaca",
    "Beach Hazards Statement": "Aviso de peligros en la playa", "Dense Fog Advisory": "Aviso de niebla densa",
    "Freeze Warning": "Advertencia de helada", "Frost Advisory": "Aviso de escarcha",
    "Cold Weather Advisory": "Aviso de frío", "Air Quality Alert": "Alerta de calidad del aire",
    "Tsunami Warning": "Advertencia de tsunami", "Tsunami Advisory": "Aviso de tsunami", "Tsunami Watch": "Vigilancia de tsunami",
    "Hazardous Materials Warning": "Advertencia de materiales peligrosos", "Earthquake Warning": "Advertencia de sismo",
    "Child Abduction Emergency": "Alerta AMBER", "Law Enforcement Warning": "Advertencia policial",
    "Shelter In Place Warning": "Advertencia de refugiarse en el lugar", "Civil Emergency Message": "Mensaje de emergencia civil",
}


def event_name(event: str, lang: str) -> str:
    return EVENT_ES.get(event, event) if lang == "es" else event


def _sites(names: list[str], lang: str) -> str:
    if len(names) <= 2:
        return (" y " if lang == "es" else " and ").join(names)
    more = len(names) - 2
    return f"{', '.join(names[:2])} y {more} más" if lang == "es" else f"{', '.join(names[:2])} and {more} more"


def _value(h: Hazard) -> str:
    if h.value is None:
        return ""
    return f"{h.value:.1f}" if h.unit == "ft" else f"{round(h.value)}"


def render(code: str, h: Hazard | None, place: Place, lang: str, now: datetime) -> str:
    ctx = {"place": place.label, "event": "", "span": "", "value": "", "time": "", "sites": "", "date": "", "category": "", "missing": "",
           "name": "", "dist_mi": "", "acres": "", "contained": "", "mag": "", "where": ""}
    if h is not None:
        as_of = h.details.get("data_as_of")
        ctx.update(
            missing=missing_text(h, lang),
            event=event_name(h.title, lang) if h.kind == "nws_alert" else h.title,
            span=span_text(h.starts_at, h.ends_at, now, lang) if h.kind == "nws_alert" else "",
            value=_value(h),
            time=time_text(h.starts_at, lang) if h.starts_at else "",
            sites=_sites(h.details.get("sites", []), lang),
            date=date_text(datetime.fromisoformat(as_of), lang) if as_of else "",
            category=AQI_CATEGORY[engine.aqi_category(h.value)][lang] if h.type == "air_quality" and h.value is not None else "",
        )
        # wildfire and quake lines carry their own facts in details
        ctx.update({k: str(v) for k, v in h.details.items() if k in ("name", "dist_mi", "acres", "contained", "mag", "where")})
    # "8 p. m." followed by the sentence's own period
    return re.sub(r"\.\.(\s|$)", r".\1", TEMPLATES[code][lang].format(**ctx))


def short_label(code: str, h: Hazard, lang: str) -> str:
    if code in SHORT:
        return SHORT[code][lang]
    if h.kind == "nws_alert":
        return event_name(h.title, lang).lower()
    return "vea abajo" if lang == "es" else "see below"


def headline(overall: str, place: Place, tops: list[str], lang: str) -> str:
    joiner = " y " if lang == "es" else " and "
    top = joiner.join(tops)
    return HEADLINES[overall][lang].format(place=place.label, top=top[:1].upper() + top[1:])


# ---- ask sd: plain facts for things that don't have an advice line (good air, mild temps, tides) ----

FACTS = {
    "forecast_temp": {"en": "Forecast high today is {value}°F.", "es": "La máxima pronosticada para hoy es {value}°F."},
    "aqi": {"en": "Air quality is {category} (AQI {value}).", "es": "La calidad del aire es {category} (AQI {value})."},
    "tide_summary": {"en": "Highest tide today is about {value} ft.", "es": "La marea más alta de hoy es de unos {value} pies."},
}

ASK = {
    "emergency": {
        "en": "This sounds like an emergency. Call 911 now and follow official alerts from AlertSanDiego. {app} can't help in an emergency.",
        "es": "Esto parece una emergencia. Llame al 911 ahora y siga las alertas oficiales de AlertSanDiego. {app} no puede ayudar en una emergencia."},
    "no_topic": {
        "en": "I don't have data on that. I can answer about heat, air quality, beach water, surf and rip currents, tides, wind, fire weather and flooding in {place}.",
        "es": "No tengo datos sobre eso. Puedo responder sobre calor, calidad del aire, agua de playa, oleaje y corrientes, mareas, viento, riesgo de incendio e inundaciones en {place}."},
    "hello": {
        "en": "Hi! I can check today's conditions in {place}. Ask about swimming, surfing, your dog, a run, the kids, or which beach is open.",
        "es": "¡Hola! Puedo revisar las condiciones de hoy en {place}. Pregunte sobre nadar, surfear, su perro, correr, los niños o qué playa está abierta."},
    "thanks": {"en": "You're welcome. Check again before you head out, conditions change.",
               "es": "De nada. Revise otra vez antes de salir, las condiciones cambian."},
    "today_only": {"en": "I only have data for today, so I can't say about later days. For today:",
                   "es": "Solo tengo datos de hoy, no puedo decir sobre otros días. Para hoy:"},
    "open_beaches": {"en": "Of the beaches I check, no water closures or serious alerts at: {names}.",
                     "es": "De las playas que reviso, sin cierres de agua ni alertas graves en: {names}."},
    "no_open_beaches": {"en": "Every beach I could check has a water closure or a serious alert today: {names}.",
                        "es": "Todas las playas que pude revisar tienen un cierre de agua o una alerta grave hoy: {names}."},
    "nothing": {
        "en": "I don't see any alerts about {topics} for {place} right now.",
        "es": "No veo alertas sobre {topics} para {place} ahora."},
    "cmp_hotter": {"en": "{there} is about {d}°F hotter than {here} today.", "es": "{there} está unos {d}°F más caliente que {here} hoy."},
    "cmp_cooler": {"en": "{there} is about {d}°F cooler than {here} today.", "es": "{there} está unos {d}°F más fresco que {here} hoy."},
    "cmp_same": {"en": "{there} and {here} have about the same high today.", "es": "{there} y {here} tienen casi la misma máxima hoy."},
    "cmp_high": {"en": "high of {high}°F", "es": "máxima de {high}°F"},
    "cmp_nohigh": {"en": "no forecast high yet", "es": "aún sin máxima pronosticada"},
    "missing": {
        "en": "I couldn't load {topics} data just now, so I can't say for {place}. Check the official source.",
        "es": "No pude cargar los datos de {topics} ahora, así que no puedo decir para {place}. Revise la fuente oficial."},
    "not_coastal": {
        "en": "{place} isn't on the coast, so I don't have beach water or surf data for it. Add a beach as a place to check it.",
        "es": "{place} no está en la costa, así que no tengo datos de agua de playa ni oleaje. Agregue una playa como lugar para revisarla."},
    "sources": {"en": "Source: {sources}.", "es": "Fuente: {sources}."},
    "stale": {"en": "Some of this data is old, check the official source.",
              "es": "Parte de estos datos son viejos, revise la fuente oficial."},
    "rate_limited": {"en": "That's a lot of questions. Try again in a few minutes.",
                     "es": "Son muchas preguntas. Intente de nuevo en unos minutos."},
}

# "why?" without the llm
WHY = {
    "water_quality": {"en": "Polluted water can carry germs that make you sick, even if it looks clean. The County keeps the sign up until the water is safe again.",
                      "es": "El agua contaminada puede tener gérmenes que enferman, aunque se vea limpia. El Condado mantiene el aviso hasta que el agua vuelva a ser segura."},
    "heat": {"en": "Heat builds up in your body faster than it feels, most of all for older people, small kids and pets.",
             "es": "El cuerpo se calienta más rápido de lo que parece, sobre todo en personas mayores, niños pequeños y mascotas."},
    "air_quality": {"en": "Fine particles and ozone irritate the lungs, and you breathe in more of them when you exercise.",
                    "es": "Las partículas finas y el ozono irritan los pulmones, y se respiran más al hacer ejercicio."},
    "rip_current": {"en": "Rip currents pull swimmers away from shore, and they are hard to see from the sand.",
                    "es": "Las corrientes de resaca alejan a los nadadores de la orilla y son difíciles de ver desde la arena."},
    "surf": {"en": "Big waves can knock people off rocks and jetties without warning.",
             "es": "Las olas grandes pueden tirar a la gente de las rocas y los muelles sin aviso."},
    "flood": {"en": "Moving water is stronger than it looks and can hide damaged roads.",
              "es": "El agua en movimiento es más fuerte de lo que parece y puede ocultar daños en el camino."},
    "fire_weather": {"en": "Dry air and wind let a small spark spread fast.",
                     "es": "El aire seco y el viento hacen que una chispa se extienda rápido."},
}

LEVEL_WORD = {"green": {"en": "all clear", "es": "todo bien"}, "yellow": {"en": "heads up", "es": "atención"},
              "red": {"en": "take care", "es": "cuidado"}}

TOPIC_NAMES = {
    "heat": {"en": "heat", "es": "calor"}, "air_quality": {"en": "air quality", "es": "calidad del aire"},
    "water_quality": {"en": "beach water", "es": "agua de playa"}, "surf": {"en": "surf", "es": "oleaje"},
    "rip_current": {"en": "rip currents", "es": "corrientes de resaca"},
    "beach_hazard": {"en": "beach hazards", "es": "peligros de playa"}, "tide": {"en": "tides", "es": "marea"},
    "wind": {"en": "wind", "es": "viento"}, "fire_weather": {"en": "fire weather", "es": "riesgo de incendio"},
    "flood": {"en": "flooding", "es": "inundación"}, "other": {"en": "other things", "es": "otras"},
    "fire": {"en": "wildfires", "es": "incendios"}, "earthquake": {"en": "earthquakes", "es": "sismos"},
    "tsunami": {"en": "tsunami", "es": "tsunami"}, "uv": {"en": "UV", "es": "UV"},
    "border": {"en": "border waits", "es": "espera en la frontera"}, "shelter": {"en": "shelters", "es": "refugios"},
    "drought": {"en": "drought", "es": "sequía"},
}


def fact(h: Hazard, lang: str) -> str | None:
    t = FACTS.get(h.kind or "")
    if t is None or h.value is None:
        return None
    cat = AQI_CATEGORY[engine.aqi_category(h.value)][lang] if h.kind == "aqi" else ""
    return t[lang].format(value=_value(h), category=cat)
