# Direct NLTHA viewer and Studio links

Start the [queue](m6_direct_queue.py.md) first. In a second shell in One_Metre, run the following commands after the dashboard appears.

```powershell
D:\condaenvs\etabs_env312\python.exe -B StepDriver/m6_direct_view.py --link-studios
D:\condaenvs\etabs_env312\pythonw.exe -B StepDriver/m6_direct_view.py
```

The link command checks both project fingerprints and the identity of the shared page. It saves a local backup before inserting one relative link. Running it again leaves that link unchanged. A future regeneration of the Studio page requires rechecking the backup first.

The installed project uses OpenSeesStudio.exe in the user's LocalAppData/Programs/OpenSees Studio folder. For the portable edition in D:\IDM Downloads\Compressed\OpenSeesStudio-0.0.93-windows\OpenSeesStudio, the viewer copies the verified project path. Use Ctrl+O, Ctrl+V and Enter in that edition. Both review the same progress page. One OpenSeesPy process solves each orientation. Closing the viewer leaves both the controller and solver workers alone.
