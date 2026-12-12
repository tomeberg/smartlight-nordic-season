# SmartLight Nordic Season

[🇬🇧 English documentation](README.md)

En uoffisiell Home Assistant-integrasjon for
Nordic Season SmartLight-juletrær.

Styr juletreet direkte fra Home Assistant over
lokalnettverket, uten skytjenester eller endringer
i den originale fastvaren.

## Funksjoner

- Lokal av- og påstyring
- Justering av lysstyrke
- Justering av animasjonshastighet
- Fire lyseffekter:
  - Combination
  - Fade-in/Fade-out
  - Steady-on
  - Twinkle-Flash
- Automatisk overvåking av tilgjengelighet
- Lagring av sist bekreftede innstillinger
- Mulighet for å endre IP-adresse
- Norsk og engelsk språkstøtte
- Ingen skykonto nødvendig

## Krav

- Home Assistant 2026.12.2 eller nyere
- Et kompatibelt Nordic Season SmartLight-juletre
- Juletreet må allerede være tilkoblet WiFi
- Home Assistant må kunne kommunisere med
  juletreet på TCP-port 8899

DHCP-reservasjon av IP-adressen anbefales.

## Installasjon med HACS

Når repositoryet er offentlig tilgjengelig:

1. Åpne HACS i Home Assistant.
2. Trykk på menyen med tre prikker.
3. Velg Custom repositories.
4. Legg til følgende repository:

   https://github.com/tomeberg/smartlight-nordic-season

5. Velg Integration som kategori.
6. Last ned SmartLight Nordic Season.
7. Start Home Assistant på nytt.

## Manuell installasjon

1. Last ned ZIP-pakken fra GitHub Releases.
2. Pakk ut arkivet i konfigurasjonsmappen
   til Home Assistant.
3. Kontroller at integrasjonen ligger i:

   custom_components/nordic_season_smartlight/

4. Start Home Assistant på nytt.

## Konfigurasjon

1. Åpne Settings > Devices & services.
2. Velg Add integration.
3. Søk etter SmartLight Nordic Season.
4. Skriv inn IP-adressen til juletreet.
5. Behold port 8899 med mindre annet er nødvendig.
6. Velg ønsket enhetsnavn.
7. Fullfør konfigurasjonen.

Integrasjonen oppretter en lysentitet og en
nummerentitet for animasjonshastighet.

## Viktige begrensninger

Juletreet bekrefter mottatte styringskommandoer,
men gir ikke verifisert tilbakemelding om
lysets faktiske tilstand.

Home Assistant viser derfor de sist bekreftede
innstillingene. Endringer utført i den originale
SmartLight-appen synkroniseres ikke automatisk.

Tilgjengeligheten kontrolleres hvert 30. sekund.

Animasjonshastigheten kan kun justeres når
integrasjonen anser juletreet som påslått.

Integrasjonen endrer ikke fastvaren og sender
ingen lysstyringskommandoer ved oppstart.

Deaktiver eventuelle tidsstyringer i den originale
appen dersom Home Assistant skal styre juletreet.

## Nettverkssikkerhet

Integrasjonen kommuniserer direkte med enheten
via ukryptert TCP på lokalnettverket.

TCP-port 8899 skal ikke eksponeres mot internett
eller videresendes gjennom ruteren.

Identitetskontrollen bidrar til å forhindre utilsiktet
styring av feil enhet. Den er ikke kryptografisk
autentisering.

## Kommunikasjon og enhetsidentitet

Integrasjonen kontrollerer både enhetens rapporterte
identifikator og dens interne enhetsnavn.

Endring av enhetsnavnet i den originale SmartLight-appen
kan føre til at integrasjonen avviser enheten.
Visningsnavnet i Home Assistant kan endres trygt.

Hver TCP-forespørsel har en tidsgrense på fem sekunder.
Opprydding av forbindelsen kan kreve ett ekstra sekund.

Kommandoer gjentas ikke automatisk. En kommunikasjonsfeil
betyr ikke nødvendigvis at kommandoen ikke ble utført.

Justering av lysstyrken sender også valgt lyseffekt,
noe som kan føre til at animasjonen starter på nytt.

## Kompatibilitet

Integrasjonen er testet med Home Assistant
2026.12.2 og én Nordic Season SmartLight-enhet.

Kompatibilitet med andre maskinvarerevisjoner
og eldre Home Assistant-versjoner er ikke verifisert.

## Testing

Prosjektet inneholder 87 automatiserte tester
som dekker protokollhåndtering, konfigurasjon,
tilgjengelighet, feilhåndtering, samtidige
operasjoner og permanent lagring.

## Feilrapportering

Rapporter feil og forbedringsforslag på:

https://github.com/tomeberg/smartlight-nordic-season/issues

## Ansvarsfraskrivelse

Dette er en uavhengig og uoffisiell integrasjon.
Prosjektet er ikke tilknyttet eller godkjent
av Nordic Season.

Originale produktnavn og varemerker tilhører
sine respektive eiere.

## Lisens

Integrasjonens egen kildekode og dokumentasjon
er lisensiert under [MIT-lisensen](LICENSE).

Tredjeparts varemerker, logoer, applikasjoner og
fastvare omfattes ikke av denne lisensen.
