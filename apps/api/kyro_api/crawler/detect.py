"""What the site says about the business: a first guess that the owner checks (FR-2.1).

Only facts found on the pages. What is not found stays empty for the owner to fill in.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from kyro_api.countries import COUNTRY_CODES
from kyro_api.crawler.extract import Content, clean, types
from kyro_api.crawler.readiness import is_organization

_SEPARATORS = re.compile(r"\s[|\u2013\u2014-]\s|\s*[|:•·]\s+")
_CITIES = (
    "Karachi", "Lahore", "Islamabad", "Rawalpindi", "Faisalabad", "Multan", "Peshawar", "Quetta",
    "Sialkot", "Gujranwala", "Hyderabad", "Bahawalpur", "Sargodha", "Sukkur", "Abbottabad",
    "Gujrat", "Sahiwal", "Mardan", "Jhelum", "Larkana", "Rahim Yar Khan", "Sheikhupura",
    "Okara", "Kasur", "Wah Cantt", "Dera Ghazi Khan", "Mirpur", "Muzaffarabad", "Gilgit",
)  # fmt: skip
_CATEGORIES = {
    "AccountingService": "accountants",
    "Attorney": "lawyers",
    "LegalService": "lawyers",
    "Dentist": "dental clinics",
    "Physician": "doctors",
    "MedicalClinic": "medical clinics",
    "Hospital": "hospitals",
    "Pharmacy": "pharmacies",
    "Restaurant": "restaurants",
    "CafeOrCoffeeShop": "cafes",
    "Bakery": "bakeries",
    "Hotel": "hotels",
    "School": "schools",
    "Preschool": "preschools",
    "CollegeOrUniversity": "colleges",
    "RealEstateAgent": "real estate agents",
    "TravelAgency": "travel agencies",
    "BeautySalon": "beauty salons",
    "HairSalon": "hair salons",
    "ExerciseGym": "gyms",
    "ClothingStore": "clothing stores",
    "FurnitureStore": "furniture stores",
    "ElectronicsStore": "electronics stores",
    "AutoRepair": "car repair shops",
    "Plumber": "plumbers",
    "Electrician": "electricians",
}


@dataclass(frozen=True)
class Detected:
    name: str | None
    category: str | None
    city: str | None
    country: str | None


def detect(pages: Sequence[Content], domain: str) -> Detected:
    nodes = [node for page in pages for node in page.jsonld if is_organization(node)]
    return Detected(
        name=_name(pages, nodes, domain),
        category=next(
            (
                _CATEGORIES[name]
                for node in nodes
                for name in sorted(types(node))
                if name in _CATEGORIES
            ),
            None,
        ),
        city=_city(pages, nodes),
        country=_country(nodes, domain),
    )


def _name(pages: Sequence[Content], nodes: Sequence[dict[str, Any]], domain: str) -> str | None:
    home = pages[0]
    for candidate in (*(node.get("name") for node in nodes), home.site_name):
        if isinstance(candidate, str) and (name := clean(candidate)):
            return name[:200]
    # The part of the title that looks like the domain: "Home | Example Dental".
    label = domain.split(".")[0].replace("-", "")
    for part in _SEPARATORS.split(home.title):
        squeezed = "".join(c for c in part.casefold() if c.isalnum())
        if squeezed and (label in squeezed or squeezed in label):
            return part.strip()[:200]
    return None


def _addresses(nodes: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    found = []
    for node in nodes:
        value = node.get("address")
        found += [a for a in (value if isinstance(value, list) else [value]) if isinstance(a, dict)]
    return found


def _city(pages: Sequence[Content], nodes: Sequence[dict[str, Any]]) -> str | None:
    for address in _addresses(nodes):
        if isinstance(city := address.get("addressLocality"), str) and clean(city):
            return clean(city)[:100]
    texts = [f"{pages[0].title} {pages[0].description}", *(page.footer for page in pages)]
    for text in texts:
        found = [city for city in _CITIES if re.search(rf"\b{city}\b", text, re.IGNORECASE)]
        if len(found) == 1:  # Several cities: the owner knows which one matters.
            return found[0]
    return None


def _country(nodes: Sequence[dict[str, Any]], domain: str) -> str | None:
    for address in _addresses(nodes):
        country = address.get("addressCountry")
        if isinstance(country, dict):
            country = country.get("name")
        if isinstance(country, str):
            if clean(country).casefold() == "pakistan":
                return "PK"
            if clean(country).upper() in COUNTRY_CODES:
                return clean(country).upper()
    return "PK" if domain.endswith(".pk") else None
