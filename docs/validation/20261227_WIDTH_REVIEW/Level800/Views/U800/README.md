# Level800 member review

The [manifest](Manifest.csv) lists the seven model and export hashes. Use the downloaded package for the standalone member browser and native project files. In the browser choose M0–M6, storey and member type. Select a symbol or a table row. Search for F342 on floor 12 or F403 on floor 13 to inspect the signed-force envelope and the provisional bar schedule.

* Open U800_M0.osmodel in the OpenSeesPy Studio and U800_M0.ospj in the Tcl Studio. Use the corresponding layout name for M1–M6.
* For Revit use the Common_U800_M0.ifc export for that layout. The member CSV maps GlobalIds to physical members and the matching solver tags.
* The geometry exports omit reinforcement solids and receiver hardware. The linear models include the corrected mass. They do not verify local contact, joint stiffness, cyclic bar development or active device behavior. Do not run earthquake histories from these geometry exports.
