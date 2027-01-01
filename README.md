# Round Pin Generator PRO for Autodesk Fusion

**3.2.0 · MIT** &nbsp; [Download Windows installer / Instalator Windows (.exe)](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_PRO_3.2.0_Setup.exe) · [Download ZIP / Pobierz ZIP](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_PRO_3.2.0.zip) · [Source](RoundPinGenerator_PRO) · [Instrukcja po polsku](RoundPinGenerator_PRO/Instrukcja_PL.txt)

Create smooth pins, single or double snap fits, or matching holes for a separate steel dowel. Pick two solid bodies in one component and sketch points or joint origins on their interface. Check the cross-section before confirming. With design history enabled, **Edit PRO pins** changes the type while keeping the pin axes in place.

## Install or update

**Windows (recommended):** Download the `.exe` installer, close Fusion and run the installer. It installs the add-in for the current Windows user, backs up an existing PRO installation outside the add-ins folder and registers an uninstaller in Windows Settings → Apps. No administrator rights or internet connection are required. The installer is 64-bit and unsigned, so Windows may show a SmartScreen warning. [Installer source and verification details](installer/README.md).

**Manual ZIP installation (Windows/macOS):**

1. Download the ZIP above. If PRO is running, stop it in **Scripts and Add-Ins** and back up your previous PRO folder outside the add-ins directory.
2. Extract the single `RoundPinGenerator_PRO` folder. On Windows, place it under `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns`. The manifest must be directly inside the PRO folder.
3. Press **Shift+S**, select the PRO add-in and run it. If needed, add the extracted folder as a local add-in. Open **Solid → Create → Round Pin Generator PRO 3.2.0**.

The add-in reads the Fusion UI language at startup. Supported languages are English, Polish, German, French, Spanish, Italian, Brazilian Portuguese, Turkish, Japanese, Korean and Simplified Chinese. English is the fallback. After changing Fusion's language, restart Fusion. Existing feature names are retained until edited.

## Wersja polska

**Instalacja automatyczna (Windows 64-bit):** [Pobierz instalator EXE](https://github.com/jacekwalczak3-sys/RoundPinGenerator/raw/refs/heads/main/RoundPinGenerator_PRO_3.2.0_Setup.exe), zamknij Fusion i uruchom instalator. Wtyczka trafi do katalogu dodatków, a poprzednia wersja PRO do `%APPDATA%\\RoundPinGenerator_PRO_Backups`. Odinstalowanie z poziomu ustawień aplikacji Windows. Instalator jest niepodpisany cyfrowo; Windows może wyświetlić ostrzeżenie SmartScreen. Przy pierwszym uruchomieniu dodatku w Fusion użyj Shift+S i zaznacz opcję uruchamiania przy starcie.

**Instalacja ręczna:** Pobierz ZIP i wypakuj folder `RoundPinGenerator_PRO` do katalogu dodatków. Przy aktualizacji najpierw zatrzymaj PRO i zachowaj kopię starej wersji poza katalogiem dodatków. W Fusion uruchom PRO przez **Shift+S** i wybierz **Bryła → Utwórz → Round Pin Generator PRO 3.2.0**. Dodatek pobiera język z ustawień Fusion przy każdym uruchomieniu.

Wybierz dwie bryły i punkty na ich styku. W jednym oknie masz kołek gładki, zatrzask pojedynczy, podwójny i otwory pod kołek stalowy. Kliknij prawym przyciskiem wpis w historii i wybierz **Edytuj kołki PRO**, aby zmienić typ lub wymiary bez przesuwania osi.

## Sizes and verification

- The three printable types have 23 shank diameters from 2 to 20 mm. The steel mode has 137 diameter and length pairs from the [Elesa+Ganter DIN 6325 catalogue](https://www.elesa-ganter.ro/siteassets/PDF/EN/DIN%206325.pdf), plus a custom 1.75 mm rod preset. Verify the supplier's dimensions and tolerance. Print a fit sample before committing to a full part.
- For Bambu Studio, verify the modifier positions and infill before slicing. A physical fit or strength test is still needed.
- Run `python -B -m unittest discover -s tests -p "test_*.py"` from the repository root. Node.js enables the preview script test. Run `tests/check_locating.py` and `tests/check_solids.py` with FreeCAD's Python for separate solid geometry checks.
- On Windows, Fusion integration tests exercised the Polish interface, all four modes, geometry changes on the timeline, and hole sizes. Language mapping and preview rendering were also checked programmatically for all 11 locales.

## License

[MIT](LICENSE). Independent add-in. This project is not affiliated with Autodesk.
