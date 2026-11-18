"""Kapitel 5: Forum per BeautifulSoup auslesen."""
from werkstatt.scraping import HoeflicherLader, tabelle_auslesen, thema_komplett, themen_auslesen

SERVER = "http://127.0.0.1:8000"
with HoeflicherLader(SERVER) as lader:
    themen = themen_auslesen(lader.laden("/forum/"), SERVER)
    for t in themen:
        print(f"{t['beitraege']:3}  {t['titel']}")
    tierheim = thema_komplett(lader, themen[1]["url"])
    print(f"\n{len(tierheim)} Beiträge im Thema „{themen[1]['titel']}“, der erste:")
    print(tierheim[0])
    mitglieder = tabelle_auslesen(lader.laden("/forum/mitglieder"), "table#mitglieder")
    print(f"\n{len(mitglieder)} Mitglieder, z. B.:", mitglieder[0])
