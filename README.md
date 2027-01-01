# Round Pin Generator PRO for Autodesk Fusion

**3.2.0 · MIT** &nbsp; [Download ZIP / Pobierz ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_PRO_3.2.0.zip) · [Source](RoundPinGenerator_PRO) · [Instrukcja po polsku](RoundPinGenerator_PRO/Instrukcja_PL.txt)

Create smooth pins, single or double snap fits, or matching holes for a separate steel dowel. Pick two solid bodies in one component and sketch points or joint origins on their interface. Check the cross-section before confirming. With design history enabled, **Edit PRO pins** changes the type while keeping the pin axes in place.

## Install or update

1. Download the ZIP above. If PRO is running, stop it in **Scripts and Add-Ins** and back up your previous PRO folder outside the add-ins directory.
2. Extract the single `RoundPinGenerator_PRO` folder. On Windows, place it under `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns`. The manifest must be directly inside the PRO folder.
3. Press **Shift+S**, select the PRO add-in and run it. If needed, add the extracted folder as a local add-in. Open **Solid → Create → Round Pin Generator PRO 3.2.0**.

The add-in reads the Fusion UI language at startup. Supported languages are English, Polish, German, French, Spanish, Italian, Brazilian Portuguese, Turkish, Japanese, Korean and Simplified Chinese. English is the fallback. After changing Fusion's language, restart Fusion. Existing feature names are retained until edited.

## Wersja polska

Pobierz ZIP i wypakuj folder `RoundPinGenerator_PRO` do katalogu dodatków. Przy aktualizacji najpierw zatrzymaj PRO i zachowaj kopię starej wersji poza katalogiem dodatków. W Fusion uruchom PRO przez **Shift+S** i wybierz **Bryła → Utwórz → Round Pin Generator PRO 3.2.0**. Dodatek pobiera język z ustawień Fusion przy każdym uruchomieniu.

Wybierz dwie bryły i punkty na ich styku. W jednym oknie masz kołek gładki, zatrzask pojedynczy, podwójny i otwory pod kołek stalowy. Kliknij prawym przyciskiem wpis w historii i wybierz **Edytuj kołki PRO**, aby zmienić typ lub wymiary bez przesuwania osi.

## Sizes and verification

- The three printable types have 23 shank diameters from 2 to 20 mm. The steel mode has 137 diameter and length pairs from the [Elesa+Ganter DIN 6325 catalogue](https://www.elesa-ganter.ro/siteassets/PDF/EN/DIN%206325.pdf), plus a custom 1.75 mm rod preset. Verify the supplier's dimensions and tolerance. Print a fit sample before committing to a full part.
- For Bambu Studio, verify the modifier positions and infill before slicing. A physical fit or strength test is still needed.
- Run `python -B -m unittest discover -s tests -p "test_*.py"` from the repository root. Node.js enables the preview script test. Run `tests/check_locating.py` and `tests/check_solids.py` with FreeCAD's Python for separate solid geometry checks.
- On Windows, Fusion integration tests exercised the Polish interface, all four modes, geometry changes on the timeline, and hole sizes. Language mapping and preview rendering were also checked programmatically for all 11 locales.

## Legacy add-in

The original `RoundPinGenerator` folder and downloads remain available for older projects. PRO has its own add-in ID. Legacy 1.x features cannot be edited with the PRO history command.

<details>
<summary>Version 1.6 and earlier · Wersja 1.6 i wcześniejsze</summary>

**Version 1.6.0 · MIT License**

Generate integrated cylindrical pins and matching sockets in two existing solid bodies for 3D printing. The snap-fit mode creates a split flexible pin with a tapered head and an internal socket shoulder. No separate pin needs to be printed.

**[Download the ready-to-install ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_v1.6.zip)**

Previous versions: [v1.5 ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_v1.5.zip), [v1.4 ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_v1.4.zip), [v1.3 ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_v1.3.zip), [v1.2 ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_v1.2.zip), [v1.1 ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_v1.1.zip), [v1.0 ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_v1.0.zip).

## What's new in v1.6 / Nowości w v1.6

- Changed or moved bodies no longer block generating more pins. A body can contain both pins and sockets.
- Before export, existing reinforcement regions are re-associated with the actual trimmed cone and coaxial shank geometry where possible. Legacy v1.2–1.5 records are supported. Circular modifiers do not require preserving rotation around the pin axis.
- If the original pin cannot be safely located, its record is preserved but marked unresolved; export does not silently place it elsewhere. The new **Skip unresolved reinforcements** checkbox (off by default) allows an explicit export without those regions. Those pins may have normal infill.
- Independent geometry tests covered moving and rotating a pin array, smooth pins, old/copy metadata, ambiguous assignments and missing geometry. Matching is heuristic, not fully associative; symmetric edits and different reinforcement settings can be ambiguous. Verify modifier location and sliced preview. Live Fusion and Bambu Studio still require testing.
- **Nie blokuje generowania kolejnych kołków po przesunięciu bryły.** Wzmacnianie jest odzyskiwane z geometrii, gdy można rozpoznać kołek. Nierozpoznane dane pozostają zapisane; do eksportu można je świadomie pominąć.

## What's new in v1.5 / Nowości w v1.5

- Revised automatic proportions for small pins below 6 mm: shorter slot, thicker solid root and reduced head protrusion. At 3 mm diameter: length 5 mm, slot depth 2.8 mm, rounded slot width 0.8 mm, solid root 1.8 mm, head protrusion 0.22 mm. Nominal radial interference with 0.15 mm clearance is 0.07 mm.
- Above and including 6 mm, the previously suggested geometry is unchanged. Manual control permits head protrusion from 0.20 mm, subject to clearance and other validation limits.
- Experimental FDM profile: verify fit and retention by printing; shorter slots increase stiffness and lower protrusion reduces required deflection and may reduce retention. No physical or live Fusion test of this version.
- [3 mm test model (Bambu 3MF with 100% modifiers)](Test_kolki_3mm_v1.5.3mf).
- Automatycznie skrócone rozcięcie dla małych kołków. Ø3 mm ma teraz 1,8 mm pełnej nasady zamiast 1,1 mm. Nowy profil jest do próbnego wydruku.

## What's new in v1.4 / Nowości w v1.4

- The add-in automatically reads the language selected in Fusion at startup, rather than the operating system language. No separate language selector is needed.
- Polish, English, German, French, Spanish and Italian translations for both commands, field labels, tips, and custom validation messages. Other languages fall back to English. System/API diagnostics may still be in English.
- Restart Fusion after changing its interface language. Keep translations.json inside the add-in folder.
- **Automatyczny język**: wtyczka przy uruchomieniu dopasowuje język do Fusion. Polski, angielski, niemiecki, francuski, hiszpański i włoski; dla innych języków angielski.
- Tested language detection, generation and export dialogs through a simulated Fusion API; real Fusion UI and Bambu Studio still require verification. The geometry is unchanged from v1.3.

## What's new in v1.3 / Nowości w v1.3

- **Auto fazka otworu 45°**: automatic 45-degree socket entrance chamfer in both smooth and snap-fit modes. Suggested size is pin diameter / 12, rounded to 0.01 mm and limited to preserve a straight section of the socket before its retaining shoulder. For a 6 mm pin and 0.15 mm radial clearance, the entrance is 7.30 mm and the throat stays 6.30 mm.
- Uncheck Auto fazka to enter a custom size; enter 0 mm to disable. The chamfer has its own auto setting independent of Auto proporcje. Pin geometry and socket shoulder remain unchanged.
- **Fazka wejściowa 45°** ułatwia wsuwanie kołków. Domyślne 0,50 mm przy Ø6 mm; można ustawić ręcznie lub wyłączyć wartością 0 mm.
- For existing pins/sockets, undo and regenerate to add the chamfer.
- Tested with independent OpenCascade geometry and measured cross-sections, including auto/manual/off modes and retention shoulder preservation. Live Fusion and Bambu Studio still require verification.
- [Example 3MF: four chamfered sockets and 100% infill modifiers](Przyklad_RoundPin_fazka_100.3mf).

## What's new in v1.2 / Nowości w v1.2

- **Reinforcement for 3MF printing** is on by default: 100% infill for each pin, including a 3 mm region in the base. Choose 20–100% infill and 0–50 mm base depth. The modifier radius adapts to the full pin head. No extra CAD bodies are created.
- **Solid → Create → Round Pin — eksport Bambu 3MF**: select the pin body (and optionally the socket body), save the 3MF, open it in Bambu Studio and set your printer/material profile. Parts are placed side by side initially. Arrange and orient them in the slicer.
- In Bambu Studio's Objects tab, verify that each pin region is a modifier, with the specified infill. Check sliced Preview before printing. If modifiers appear as printable geometry, stop. The file is not intended for generic 3MF viewers or unsupported slicers.
- The model-only export stores Bambu part-level overrides but no printer or filament profile. Standard STL export remains unchanged. Version 1.6 attempts to recover modifier locations after moving/editing the CAD body; matching is not fully associative. Regenerate pins originally created with v1.0 or v1.1.
- **Wzmocnienie do druku 3MF**: domyślnie 100% i 3 mm w głąb nasady. Wybierz bryły w nowym poleceniu eksportu. W Bambu Studio sprawdź typ modyfikatorów i podgląd wypełnienia przed drukiem.
- Experimental: XML/ZIP structure and independent lib3mf read passed, as did CAD geometry coverage for four pins. Live Fusion and Bambu Studio slicing are not yet tested.

## What's new in v1.1 / Nowości w v1.1

- **Auto proportions** (Auto proporcje) is enabled by default. Change the pin diameter to automatically calculate the protruding length, head protrusion, taper, split depth and width. Uncheck to edit geometry manually. Radial/axial clearance and extra socket depth remain independently editable. Small diameters use practical minimum feature sizes.
- **Auto proporcje**: zmiana średnicy automatycznie przelicza geometrię. Odznacz, aby przejść do trybu ręcznego. Luzy i zapas dna nie zmieniają się automatycznie.
- Updating / Aktualizacja: stop the add-in in Shift+S, close Fusion, replace the original RoundPinGenerator folder with the new one, then launch and enable the add-in again.

## English

### Features
- Smooth alignment/press-fit pins or round snap-fit pins.
- Matching blind sockets with an internal retaining shoulder in snap-fit mode.
- Adjustable diameter, protruding length, radial and axial clearances, split width and depth, and snap head geometry.
- Select 1–50 joint origins and generate all connectors in one operation.
- Automatic orientation detection and basic geometry validation.
- Automatic multilingual command dialogs.

### Installation on Windows
1. Download and extract the ZIP.
2. Press Win+R and enter `%appdata%\Autodesk\Autodesk Fusion 360\API\AddIns`.
3. Copy the extracted **RoundPinGenerator** folder into AddIns. The Python and manifest files must be directly inside that folder.
4. In Fusion, press Shift+S (Scripts and Add-Ins). Find RoundPinGenerator and enable Run. Optionally enable Run on Startup.
5. Find the command in **Solid → Create → Round Pin Generator**.

### Usage
Use a Hybrid design with two separate solid bodies that share a flat mating surface. Create a Joint Origin at each connector location, with its Z axis perpendicular to the mating surface. The two bodies and joint origins must belong to the same local component.

Open Round Pin Generator, choose a connector type, set dimensions, select the body that receives the pins and the body that receives the sockets, then select the joint origins. Click OK. Hide each body in turn or use a section analysis to inspect the result.

| Default snap-fit setting | mm |
|---|---:|
| Pin shank diameter | 6 |
| Protruding length | 10 |
| Radial clearance (per side) | 0.15 |
| Socket bottom clearance | 0.6 |
| Radial snap head protrusion | 0.5 |
| Taper length | 2.5 |
| Split depth | 7 |
| Split width | 1.2 |
| Axial clearance | 0.2 |

The socket entrance diameter is 6.30 mm with these defaults. The wider internal chamber is 7.30 mm. Adjust clearances to your printer, material and orientation. Test a single pin first.

### Status and limitations
Version 1.6 is experimental; the 1.1 features remain available. Automatic dimensions, manual override and unchanged clearances were verified with a simulated input dialog; geometry was checked for diameters from 2 to 50 mm. The new dialog still needs a live Fusion test. Python syntax and the default geometry with five connectors were checked using an independent OpenCascade geometry test; the first user test successfully generated integrated pins in Fusion. Socket fit, retention force, durability and physical prints have not yet been validated. No live preview or fully associative dimensions: undo and regenerate to change settings. Only local bodies in the same component are supported. Do not rely on unvalidated printed connectors in safety-critical applications.

## Polski

Wtyczka automatycznie wykonuje okrągłe kołki w pierwszej bryle i dopasowane gniazda w drugiej. Dostępny jest kołek gładki oraz sprężysty zatrzask na klik. Ustawienia automatycznie dopasowują się do języka Fusion (polski, angielski, niemiecki, francuski, hiszpański, włoski).

**Instalacja:** pobierz gotowy ZIP, rozpakuj folder RoundPinGenerator i skopiuj go do `%appdata%\Autodesk\Autodesk Fusion 360\API\AddIns`. W Fusion naciśnij Shift+S, włącz dodatek, a następnie otwórz **Bryła → Utwórz → Round Pin Generator**.

**Użycie:** przygotuj dwie stykające się bryły w projekcie hybrydowym. Na powierzchni styku utwórz początki połączenia (Joint Origins), wybierz obie bryły i wszystkie punkty. Po zatwierdzeniu kołki będą integralną częścią pierwszej bryły, a druga będzie miała otwory.

Szczegóły: [Instrukcja po polsku](RoundPinGenerator/Instrukcja_PL.txt).

Wersja eksperymentalna 1.6: wykonaj próbę na pojedynczym kołku, zanim wydrukujesz docelową część. Nie potwierdzono jeszcze fizycznego pasowania i wytrzymałości.

## License

[MIT](LICENSE). Independent add-in; not affiliated with Autodesk.


[Przykładowy model do testu Bambu Studio: 4 kołki, 100%](Przyklad_RoundPin_100.3mf).


</details>

[MIT License](LICENSE)
