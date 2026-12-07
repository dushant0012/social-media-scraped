"""Seed competitors (from the boss's competitor sheet) and default hashtags."""
from sqlalchemy import select

from app.db import session_scope
from app.models import Competitor, Setting

# (name, website, best-guess IG handle). Guesses stay unverified until someone confirms them
# in the Competitors page; None = resolve from website.
RETAIL = [
    ("Windsor", "https://www.windsorstore.com/", "windsorstore"),
    ("Lulus", "https://www.lulus.com/", "lulus"),
    ("Lucy in the Sky", "https://www.lucyinthesky.com/", "lucyinthesky"),
    ("House of CB", "https://www.houseofcb.com/", "houseofcb"),
    ("Oh Polly", "https://us.ohpolly.com/", "ohpolly"),
    ("MESHKI", "https://www.meshki.us/", "meshki"),
    ("Hello Molly", "https://www.hellomolly.com/", "hellomolly"),
    ("Princess Polly", "https://us.princesspolly.com/", "princesspolly"),
    ("Fashion Nova", "https://www.fashionnova.com/", "fashionnova"),
    ("Selfie Leslie", "https://www.selfieleslie.com/", "selfieleslie"),
    ("Baltic Born", "https://balticborn.com/", "balticborn"),
    ("Azazie", "https://www.azazie.com/", "azazie"),
    ("Dress the Population", "https://www.dressthepopulation.com/", "dressthepopulation"),
    ("Babyboo Fashion", "https://www.babyboofashion.com/", "babyboofashion"),
    ("Showpo", "https://www.showpo.com/", "showpo"),
    ("Beginning Boutique", "https://www.beginningboutique.com/", "beginningboutique"),
    ("PrettyLittleThing", "https://www.prettylittlething.us/", "prettylittlething"),
    ("Commense", "https://thecommense.com/", "thecommense"),
    ("SHEIKE", "https://www.sheike.com.au/", "sheike"),
    ("Red Dress", "https://www.reddress.com/", None),
]
WHOLESALE = [
    ("LaDivine", "https://ladivine.com/", None),
    ("May Queen", "https://mayqueenusa.com/", None),
    ("LA Merchandise", "https://lamerchandise.com/", None),
    ("Lara New York", "https://buylara.com/", None),
    ("Dancing Queen Dress", "https://dancingqueendress.com/", None),
    ("Sherri Hill", "https://www.sherrihill.com/", "sherrihill"),
    ("Nox Anabel", "https://www.noxanabel.com/", None),
    ("Andrea & Leo Couture", "https://andrealeocouture.com/", None),
    ("Colors Dress", "https://www.colorsdress.com/", None),
    ("Mac Duggal", "https://macduggal.com/", "macduggal"),
    ("Juliet Dresses", "https://julietdresses.com/", None),
    ("Verte Wholesale", "https://www.verteusa.com/", None),
    ("Singh Impex", "https://singhimpex.com/", None),
    ("AMARRA", "https://www.amarra.com/", None),
    ("New Yorkers Apparel", "https://newyorkersapparel.com/", None),
    ("Jovani", "https://www.jovani.com/", None),
    ("EUREKA", "https://www.fashioneureka.com/", None),
    ("GLS Collective", "https://glscollective.com/", None),
]

DEFAULT_HASHTAGS = [
    "promdress", "homecomingdress", "hocodress", "weddingguestdress", "eveningdress",
    "cocktaildress", "formaldress", "bridesmaiddress", "motherofthebride", "quinceanera",
    "dresstryon", "tryonhaul", "grwmprom", "partydress", "holidaydress",
]


def seed() -> None:
    with session_scope() as s:
        if not s.scalar(select(Competitor.id).limit(1)):
            for seg, rows in (("retail", RETAIL), ("wholesale", WHOLESALE)):
                for name, site, handle in rows:
                    s.add(Competitor(name=name, segment=seg, website=site, ig_handle=handle, verified=False))
        if not s.get(Setting, "hashtags"):
            s.add(Setting(key="hashtags", value=DEFAULT_HASHTAGS))
