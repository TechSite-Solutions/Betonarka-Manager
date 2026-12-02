# Betonárka — týdenní plánovač objednávek betonu

Webová aplikace pro plánování dodávek betonu, čerpadel, úkolů a poznámek. Uživatelské rozhraní je v češtině.

## Vývoj ERP — začněte zde

Na větvi `feature/erp-foundation` je samostatný ERP vývoj (Django/PostgreSQL, React/TypeScript). Pro pokračování bez historie chatu otevřete [HANDOVER](docs/HANDOVER.md), [PROJECT_STATUS](docs/PROJECT_STATUS.md), [ROADMAP](docs/ROADMAP.md), [REQUIREMENTS](docs/REQUIREMENTS.md) a [TESTING](docs/TESTING.md). ERP není připraveno k produkčnímu nasazení. Aktuální kontrolní bránu uvádí PROJECT_STATUS; veřejné demo a původní plánovač se nemění. Repozitář je veřejný, používejte pouze syntetická data.

Níže je návod pro původní statický plánovač, nikoli ERP. ERP lokální spuštění: [ERP-DEVELOPMENT](docs/ERP-DEVELOPMENT.md).

## Spuštění

**Windows:** Spusťte `start-windows.bat`. Potřebujete Python 3. Prohlížeč se otevře na adrese `http://127.0.0.1:8765/`.

**Linux/macOS:** Spusťte `python3 launcher.py` a otevřete stejnou adresu.

Soubory `index.html`, `weekboard.css` a `concrete.css` tvoří statickou webovou aplikaci. Pouhé otevření `index.html` funguje pro prohlížení, ale pro dlouhodobé ukládání dat je vhodnější místní server se stálou adresou.

## Týdenní plán

- **Plán betonárky** je úvodní obrazovka s hodinami 06:00–21:00, pondělím až nedělí a bočními bloky **MĚSÍC**, **ÚKOLY**, **VELMI DŮLEŽITÉ**, **NEZAPOMEŇ**.
- Klikněte do volné hodinové buňky nebo na symbol **▣** a založte objednávku betonu.
- Symbol **+** slouží pro běžný úkol, který může mít prioritu, barvu, popis a termín.
- Šipkami lze přepínat týdny; tlačítko **Tento týden** zobrazí aktuální týden.
- Poznámky k jednotlivým dnům a týdenní seznam úkolů lze upravovat přímo na ploše.
- **Tisk / PDF** otevře tiskový dialog. Pro papírový týdenní plán je vhodná orientace na šířku, ideálně formát A3.

## Objednávky betonu

Každá objednávka obsahuje:
- **Zákazník**, datum a čas dodávky.
- **Třída betonu** (např. C20/25, C25/30, CP25) a **množství v m³**.
- **Frakce** (volitelná).
- **Čerpadlo**: bez čerpadla, malé čerpadlo, nebo velké čerpadlo; u velkého se vyžaduje délka ramene nejméně 36 m. Toto rozlišení je pravidlo aplikace, nikoli obecná technická norma.
- **Adresa stavby**, kontaktní osoba, telefon, nepovinný e-mail.
- **Stav objednávky** a poznámka pro obsluhu nebo řidiče.

Nová objednávka se zadává ve formuláři. Po uložení se zobrazí v režimu **pouze pro čtení**. Úpravy jsou možné až po kliknutí na **Upravit**. Samostatná funkce **Rychlá změna termínu** mění pouze datum a čas; má tlačítka ±1 den, ±1 hod. a ±30 min. V přehledu objednávek lze vyhledávat zákazníky, kontakty, typy betonu a adresy.

## Ukládání a zálohování

Veškerá data se ukládají do `localStorage` prohlížeče na adrese `http://127.0.0.1:8765/`. **Klíč úložiště `den-za-dnem-planner-v1` zůstal nezměněn**, aby bylo možné otevřít starší záznamy. Export vytváří soubor JSON; import nahradí aktuální záznamy po potvrzení.

**Pozor:** Kontakty a adresy zákazníků jsou citlivé údaje. V této místní verzi nejsou zálohy šifrované. Neposílejte exporty do veřejného repozitáře a nezadávejte skutečné klientské údaje na veřejném demowebu. Aplikace dosud neposkytuje sdílenou databázi ani synchronizaci uživatelů.

## Původní projekt a veřejná ukázka

- Zdrojový kód: https://github.com/TechSite-Solutions/Betonarka-Manager
- Veřejná ukázka je oddělená od běžné pracovní verze a obsahuje pouze smyšlené údaje.
- Použití GitHub Pages **neznamená soukromý přístup**. Nezakládejte reálné objednávky ve veřejném demu.

## Rozhraní v češtině

Přeloženo: plánování týdnů a dnů, dialogy objednávek, zobrazení a editace, změny termínů, upozornění, tlačítka, tisk, poznámky, úkoly a konzolové hlášky místního serveru. Datový formát a interní identifikátory polí zůstaly zachovány.
