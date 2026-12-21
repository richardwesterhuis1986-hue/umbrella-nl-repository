# Umbrella Nederlands – bouw- en updateproject

Deze map bevat de onafhankelijke buildketen voor een Nederlandse Umbrella Kodi-repository.

## Status van de vertaling

De huidige build past 611 gecontroleerde Nederlandse vertaaloverschrijvingen toe op de officiële Nederlandse taalbestanden. In de laatste build zijn 658 oorspronkelijk lege vertaalregels ingevuld; de resterende lege regels zijn merknamen, API-namen, resoluties of technische identificaties die bewust ongewijzigd blijven.

## Wat de build doet

1. Haalt de officiële Umbrella-broncode op uit `umbrellaplug/umbrellaplug.github.io`, map `omega/plugin.video.umbrella`.
2. Behoudt de oorspronkelijke add-on-ID `plugin.video.umbrella` zodat Kodi-instellingen en bestaande verwijzingen behouden blijven.
3. Past gecontroleerde Nederlandse vertalingen toe op basis van string-ID en de exacte Engelse brontekst.
4. Slaat gewijzigde of verwijderde upstream-teksten over in plaats van mogelijk verkeerde vertalingen toe te passen.
5. Controleert printf-placeholders en Kodi-opmaakcodes vóór een vertaling wordt toegepast.
6. Maakt een buildvingerafdruk van de upstream-commit, het Nederlandse bronbestand, de vertaaloverschrijvingen en het buildscript. Bij iedere relevante wijziging wordt het derde versienummer verhoogd, ook bij alleen een vertaalupdate of wanneer upstream geen versie-update uitbrengt.
7. Bouwt de Umbrella-installatie-ZIP, een aparte volledige gelokaliseerde GPL-broncode-ZIP met ook de buildscript- en vertaalbestanden, de Kodi repository-add-on, `addons.xml` en MD5-checksum.
8. Publiceert de geteste statische repository naar de staging-branch `gh-pages` en bewaart een Actions-buildartifact. Publicatie naar de aparte openbare repository gebeurt pas nadat de benodigde repository-instellingen zijn ingevuld.

## Automatische updates

De GitHub Actions-workflow controleert dagelijks de officiële upstream-bron. Bij wijzigingen in de upstream-bron, de vertaaloverschrijvingen of het buildscript wordt een nieuwe Nederlandse build gemaakt met een hoger versienummer. De vertalingen worden bij iedere build opnieuw toegepast en bestaande Kodi-instellingen blijven behouden doordat de oorspronkelijke add-on-ID intact blijft.

## Eenmalige Kodi-installatie

1. Download `repository.umbrella.nl-1.0.0.zip` vanaf de openbare GitHub Pages-pagina nadat de aparte repository is aangemaakt en gepubliceerd.
2. Installeer deze via Kodi → Add-ons → Add-onbrowser → Installeren vanuit zipbestand.
3. Open de Umbrella NL Repository en installeer Umbrella.
4. Staat Umbrella al op Kodi? Open de informatiepagina van Umbrella en kies **Bijwerken** om eenmalig naar de Nederlandse repository over te stappen.
5. Stel Kodi → Instellingen → Add-ons → Updates → **Officiële add-ons bijwerken vanuit** in op **Elke repository**.
6. Schakel automatische updates in.

De originele add-on-ID blijft `plugin.video.umbrella`; instellingen en accounts blijven daardoor aan dezelfde addon gekoppeld.

## Publicatie en privacy

De testbuild staat op de branch `gh-pages` van de private projectrepository `plugin.video.nova`. Deze branch is alleen bedoeld voor validatie en is niet publiek installeerbaar. De meest recente build en alle kwaliteitstests zijn geslaagd voor Umbrella NL-versie `6.8.19`.

Voor de productiepublicatie wordt een aparte openbare repository gebruikt:

`umbrella-nl-repository`

De openbare release bevat de installatiebestanden, metadata en een aparte volledige gelokaliseerde GPL-broncode-ZIP. De openbare repository is aangemaakt, maar bevat nog geen gepubliceerde releasebestanden. De automatische publicatie is klaar voor activering zodra de toegangsinstellingen zijn ingevuld. De private repository `plugin.video.nova` blijft privé.

## Licentie

De upstream-bron bevat `LICENSE.txt` (GPL-3.0). De aparte source-ZIP bevat naast de volledige add-onbroncode ook de GPL-licentie, `build.py`, `translation-overrides.json`, vertaalaudit, tests en upstream-herkomst. De private ontwikkelrepository is niet nodig om deze bronbestanden te verkrijgen.
