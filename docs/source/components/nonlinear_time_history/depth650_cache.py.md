# Depth650 coupling demand and worker memory

[Source](../../../../components/nonlinear_time_history/depth650_cache.py) · [Tests](../../../../tests/test_depth650_cache.py) · [Runner](damped_outrigger.py.md)

`ready(job)` reads the existing ULS hinge demand to decide whether the scheduler can use the lower startup memory allowance for a further worker. It applies only to Depth650_4000 nonlinear RC jobs with designed reinforcement and hinged coupling beams. A missing, changed, malformed or unsupported input returns `False`. The scheduler must then budget for the full setup. The helper never writes the cache or calls a solver.

The filename uses 12-character prefixes. The check compares the full assembled-model and configuration hashes, including the current files on disk, and verifies layout, coupling geometry and all 100 positive modal shear demands. It uses the [hinge validator](../../../../components/model/lintel_beam_hinge.py) for the 32 physical supports, distributed source mass, gravity removal, effective modal mass, wall jambs and damper assignments.

The 40-mode elastic hinge calculation uses the default [runner spectrum](../../../../components/nonlinear_time_history/damped_outrigger.py) with soil C, Z 0.35, I 1.0, Rμ 3.5, Ωu 1.4, Ωs 1.2 and 5% damping. Transient damping is a separate input. The worker still validates its own inputs. A cache hit says nothing about member strength or earthquake performance.
