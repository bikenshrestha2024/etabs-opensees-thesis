# Test of the queue control

[Source](../../../tests/test_queue_control.py) · [Module guide](../components/ui/queue_control.py.md)

Uses real control folders and no solver. It checks that Pause all reaches every open run and lists those in setup, that a held queue starts nothing, that a new limit works while the queue runs, that wrong limit files change nothing, that a second Start all repeats no waiting job, that Start selected moves a waiting run to the front and adds a closed one, that a second queue waits for memory beside a working one, and that Stop and Resume say that a closed run starts again from 0 s.
