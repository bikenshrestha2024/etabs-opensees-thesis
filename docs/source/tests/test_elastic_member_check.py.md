# Tests of the elastic member check

[Test](../../../tests/test_elastic_member_check.py) · [Module](../components/linear_time_history/member_check.py.md)

- Member forces from the modes agree with a direct OpenSees time history within 1%.
- P-Delta lengthens the periods as a second-order model does. An unstable building is refused.
- The chosen instants contain the governing one, and the quick search finds the same as the full search.
- The ductility factor divides only the earthquake part.
- More than 7 records give the mean, fewer the largest value.
- The storey drift includes the turn of the floor.
- A pier gets more vertical bars only when the records ask for them, and its size stays. A pier that no bars can help is reported.
- The saved modes give back the force history of a member.

```powershell
python -m pytest -q tests/test_elastic_member_check.py
```
