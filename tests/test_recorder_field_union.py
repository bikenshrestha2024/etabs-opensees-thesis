"""Exact CSV serialization regression for the shared recorder field union."""
import csv
import random
from collections import UserDict

import pytest

from components.shared.response_recorders import _ordered_fields, write_rows


class _ReverseDict(dict):
    """Exercise a dictionary subclass whose iteration is not dict order."""

    def __iter__(self):
        return iter(tuple(super().__iter__())[::-1])


def _reference_fields(rows):
    return list(dict.fromkeys(key for row in rows for key in row))


def test_randomized_mixed_mapping_csv_bytes(tmp_path):
    rng = random.Random(8317)
    keys = ['time_s', 'ux', 'uy', 'extra', 'label']
    before = tmp_path / 'old.csv'
    after = tmp_path / 'new.csv'
    for _ in range(200):
        rows = [
            rng.choice([dict, UserDict, _ReverseDict])({
                key: rng.choice([0., -0., None, 'a,b', 'line\nbreak',
                                 rng.uniform(-1e5, 1e5)])
                for key in rng.sample(keys, rng.randrange(6))
            })
            for _ in range(rng.randrange(1, 50))
        ]
        original = [dict(row) for row in rows]
        assert _ordered_fields(rows) == _reference_fields(rows)
        with before.open('w', newline='', encoding='utf-8-sig') as stream:
            writer = csv.DictWriter(stream, fieldnames=_reference_fields(rows))
            writer.writeheader()
            writer.writerows(rows)
        assert write_rows(after, iter(rows)) == after
        assert after.read_bytes() == before.read_bytes()
        assert [dict(row) for row in rows] == original


def test_first_key_order_and_empty_input(tmp_path):
    rows = [{'b': 1, 'a': 2}, {'c': 3, 'b': 4}, {'a': 9, 'd': 0}]
    assert _ordered_fields(rows) == ['b', 'a', 'c', 'd']
    assert _ordered_fields([]) == []
    with pytest.raises(ValueError, match='Cannot write an empty'):
        write_rows(tmp_path / 'empty.csv', [])
    assert not (tmp_path / 'empty.csv').exists()
