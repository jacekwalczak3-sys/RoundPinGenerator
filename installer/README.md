# Round Pin Generator PRO 3.2.0 – Windows installer

Native 64-bit Windows GUI installer, no network connection or administrator rights required. The exact files from the repository's 3.2.0 ZIP are embedded. Polish Windows UI language selects Polish; all other languages use English.

- Close Autodesk Fusion before installation or removal. Start Fusion once if its standard profile folder has not been created.
- Setup installs into `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\RoundPinGenerator_PRO`. Existing PRO installations are moved into `%APPDATA%\RoundPinGenerator_PRO_Backups` before replacement. The backup is restored if the staged installation cannot be moved into the add-ins folder.
- Activate the add-in in Fusion via Shift+S and enable Run on Startup if desired. Setup does not enable Fusion add-ins automatically or modify other add-ins.
- Uninstall from Windows Settings → Apps → Installed apps → Round Pin Generator PRO 3.2.0. The installed files are moved to the backup folder; backups and the uninstaller itself are intentionally retained. Alternatively, close Fusion and remove its RoundPinGenerator_PRO folder manually.
- The executable is unsigned. Windows may show a SmartScreen warning. Do not disable SmartScreen or antivirus.

## Build and verification

From this repository on Linux x86-64, with Python 3, GCC and GNU binutils:

```sh
python3 installer/build_setup.py
python3 installer/test_setup.py
```

The test maps the compiled executable and substitutes Windows APIs on Linux. It exercises a running-Fusion guard, cancellation, installation, byte-for-byte package verification, failed-update rollback, successful upgrade with backup and uninstall. It does not test Windows's executable loader, native dialogs, SmartScreen, or integration with Fusion; those require a real Windows test.

SHA-256 of the published executable:
`6953abfbb03b831a42f6c4ba0c707f09007a0ea4d39dd993f52a28026e7e2850`
