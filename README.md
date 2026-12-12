# Make All Read-Only for Autodesk Fusion

A macOS add-in for **Autodesk Fusion for Personal Use**. Click the lock icon under **Design → Utilities → Read-Only** to make eligible files read-only and free up editable document slots.

## Installation

1. Download `MakeAllReadOnly-macOS.zip` from the [latest release](https://github.com/cznlde/fusion-make-all-read-only/releases/latest) and unzip it.
2. If an older version is running, stop it in **Scripts and Add-Ins → Add-Ins**.
3. In Finder, press **Shift–Command–G** and open this folder:

   ```text
   ~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns
   ```

4. Copy the entire `MakeAllReadOnly` folder into `AddIns`. You can also add the extracted folder from the **Add-Ins** tab in Fusion.
5. Restart Fusion or select the add-in and click **Run**. **Run on Startup** is enabled by default.
6. In **Design → Utilities**, click the lock icon in the **Read-Only** panel. The command is also available in the **Add-Ins** menu.

[Autodesk's add-in installation guide](https://help.autodesk.com/view/fusion360/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FHow-to-install-an-ADD-IN-and-Script-in-Fusion-360.html)

## What happens when you click the button

- The add-in processes the files in Fusion's **Editable** list one at a time, across the projects represented in that list.
- Documents with unsaved changes are skipped and left open. New documents that have never been saved are outside the Editable list.
- Tabs that were already open stay open. The add-in closes only unchanged tabs it opened itself, after Fusion reports the file as read-only and removes it from the Editable list.
- If Fusion cannot confirm the status within 15 seconds, the batch stops and leaves the affected tab open. The report shows each file's outcome and the remaining editable count when available.
- The batch runs when you click the button. Startup only registers the toolbar command.

## Compatibility and testing

The add-in uses Fusion's internal `ActiveDocumentDeactivateCommand`, which Autodesk does not document as a public API. Tests in Fusion confirmed that the batch can make files read-only, close tabs it opened, and skip documents with unsaved changes. The dedicated **Utilities** toolbar panel in v1.2.2 has yet to be verified in Fusion.
