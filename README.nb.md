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
- Deaktivering av begge interne tidsur
- Automatisk klokkesynkronisering
- Automatisk gjenoppkobling uten å endre lys eller tidsur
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

Slik installerer du integrasjonen med HACS:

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

Integrasjonen oppretter tre entiteter:

- Lys: av/på, lysstyrke og lyseffekter.
- Nummer: animasjonshastighet fra 0 til 100 %.
- Knapp: Deaktiver interne tidsur.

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

## Interne tidsur

Bruk knappen Deaktiver interne tidsur for å deaktivere
begge tidsurene som er lagret i enheten.

Begge tidsur erstattes med deaktiverte standardinnstillinger
(18:00 til 06:00). Tidligere tidsinnstillinger beholdes ikke.

Vi anbefaler å samle tidsstyringen i Home Assistant. Da kan
samme automasjon ta hensyn til dagslys, tilstedeværelse og
nattmodus. Et aktivt tidsur i kontrollboksen kan slå på lyset
selv om Home Assistant har slått det av. Trykk på knappen én
gang hvis du vil bruke bare Home Assistant til tidsstyring.
Hvis du heller vil beholde tidsurene, lar du knappen være urørt.

## Automatisk klokkesynkronisering

Enhetens klokke synkroniseres:

- Ved første planlagte anledning etter oppstart.
- Hvert tiende minutt, ved sekund 30.
- Etter vellykket gjenoppretting etter kommunikasjonsfeil.
- Uavhengig av om juletreet er på eller av.

Klokkesynkronisering forsøkes mellom sekund 25 og 35
i det planlagte minuttet. Mislykkede forsøk gjentas
ved et senere egnet minutt.

Enheten bekrefter kommandoen med timer og minutter,
men tilbyr ikke direkte avlesning av klokken.
Nøyaktighet på sekundnivå kan ikke garanteres.

## Etter et nettbrudd

Når kontrollboksen svarer igjen og identiteten er bekreftet,
blir enhetene tilgjengelige. Home Assistant beholder de siste
bekreftede verdiene. En kommando som mangler bekreftelse,
kan ha blitt utført, så faktisk tilstand kan avvike.

Gjenoppkobling endrer verken lys, effekt, hastighet eller tidsur.
Bare klokkesynkroniseringen gjenopptas automatisk. Knappen
for tidsur må aktiveres uttrykkelig, også etter et nettbrudd.

## Permanent tilstandslagring

Integrasjonen lagrer sist bekreftede av/på-tilstand,
lysstyrke, lyseffekt og animasjonshastighet.

Verdiene gjenopprettes når Home Assistant starter på nytt,
uten at lysstyringskommandoer sendes på nytt til enheten.

Mislykket lagring forsøkes på nytt ved senere vellykkede
operasjoner eller tilgjengelighetskontroller. Dersom
Home Assistant stopper før vellykket lagring, kan de
nyeste innstillingene gå tapt.

Lagrede innstillinger er antatt tilstand, ikke verifisert
fysisk tilstand.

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

Integrasjonen gjentar ikke lys- eller tidsurkommandoer automatisk.

En kommunikasjonsfeil betyr ikke nødvendigvis at
kommandoen ikke ble utført.

Justering av lysstyrken sender også valgt lyseffekt,
noe som kan føre til at animasjonen starter på nytt.

## Kompatibilitet

Integrasjonen er testet med Home Assistant
2026.12.2 og én Nordic Season SmartLight-enhet.

Kompatibilitet med andre maskinvarerevisjoner
og eldre Home Assistant-versjoner er ikke verifisert.

## Testing

De automatiserte testene dekker:

- TCP-protokoll og validering av kommandobekreftelser.
- Konfigurasjon og identitetskontroll.
- Tilgjengelighet og gjenoppretting.
- Kommandoer for interne tidsur.
- Klokkesynkronisering og overgang til sommer- og vintertid.
- Samtidige operasjoner og kansellering.
- Permanent lagring og håndtering av lagringsfeil.
- Entitetsfunksjoner og konsistente oversettelser.
- Integrasjonens livssyklus og tidsplanlegging.

Fysiske tester på én kompatibel enhet har verifisert:

- Alle 13 planlagte lysstyringskontroller.
- Deaktivering av begge interne tidsur.
- Bekreftelser på periodisk klokkesynkronisering.
- Klokkesynkronisering etter omstart av Home Assistant.
- Gjenoppretting av lagret tilstand etter omstart.
- Uendret fysisk lystilstand under omstart.

Automatiske tester simulerer nettbrudd. Gjenoppkobling i
denne versjonen er ennå ikke testet på en fysisk kontrollboks.

Tidsplanlegging ved ekstreme forsinkelser i hendelsesløkken
er ikke fullstendig verifisert.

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
