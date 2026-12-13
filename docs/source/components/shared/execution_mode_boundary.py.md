# components/shared/execution_mode_boundary.py

Registry of modules by execution mode: `DIRECT_OPENSEES_MODULES` (operate on a converted OpenSees model folder) and `ETABS_COMPARISON_MODULES` (read ETABS tables, EDB or API). A direct module must not import an ETABS-comparison or GUI module at load; the comparison side may import direct modules. `FORBIDDEN_FOR_DIRECT` lists the module-name fragments the test searches for in a fresh interpreter. Update the registry when a module gains a direct entry.
