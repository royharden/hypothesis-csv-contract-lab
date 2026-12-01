"""Synthetic contracts, including explicit independent wire-format examples."""

import socket
import unittest
from unittest.mock import patch

from hypothesis import example, given, settings, strategies as st

from csv_contract import ContractError, decode, encode

settings.register_profile("offline", derandomize=True, max_examples=100,
                          database=None, deadline=None)
settings.load_profile("offline")
scalar = st.characters(blacklist_categories=("Cs",))
identifiers = st.text(scalar, min_size=1, max_size=6)
values = st.text(scalar, max_size=80)
records = st.lists(st.fixed_dictionaries({"id": identifiers, "value": values}),
                   max_size=8, unique_by=lambda row: row["id"])


class ContractTests(unittest.TestCase):
    @given(records)
    @example([{"id": "a", "value": 'comma, quote" LF\n CRLF\r\n caf\u00e9'}])
    def test_roundtrip(self, rows):
        self.assertEqual(decode(encode(rows)), sorted(rows, key=lambda row: row["id"]))

    @given(records, st.data())
    def test_permutations(self, rows, data):
        permutation = data.draw(st.permutations(rows))
        self.assertEqual(encode(rows), encode(permutation))

    @given(identifiers, values, values)
    def test_duplicate_property(self, identifier, first, second):
        rows = [{"id": identifier, "value": first}, {"id": identifier, "value": second}]
        with self.assertRaisesRegex(ContractError, "duplicate"):
            encode(rows)

    def test_adversarial_wire_examples(self):
        for value, field in [
            ("a,b", '"a,b"'), ('a"b', '"a""b"'), ("a\nb", '"a\nb"'),
            ("a\r\nb", '"a\r\nb"'), ("a\rb", '"a\rb"'), ("\u96ea", "\u96ea"),
            ("", ""), ("e\u0301", "e\u0301"), ("\x00", "\x00"),
        ]:
            with self.subTest(value=value):
                wire = ("id,value\r\na," + field + "\r\n").encode("utf-8")
                rows = [{"id": "a", "value": value}]
                self.assertEqual(encode(rows), wire)
                self.assertEqual(decode(wire), rows)

    def test_comma_contract(self):
        # Mutation target: independent expected bytes, not encode/decode agreement.
        self.assertEqual(encode([{"id": "a", "value": "x,y"}]),
                         b'id,value\r\na,"x,y"\r\n')

    def test_empty_and_buffers(self):
        self.assertEqual(encode([]), b"id,value\r\n")
        for source in ["id,value", "id,value\r\n", b"id,value\r\n",
                       bytearray(b"id,value\r\n"), memoryview(b"id,value\r\n")]:
            self.assertEqual(decode(source), [])

    def test_order_and_eof(self):
        self.assertEqual(decode('id,value\r\nz,last\r\na,"first"'),
                         [{"id": "a", "value": "first"}, {"id": "z", "value": "last"}])

    def test_rejections_are_atomic(self):
        bad = ["", "id,wrong\r\n", "value,id\r\n", '"id",value\r\n',
               "\ufeffid,value\r\n", "id,value\n", "id,value\r\n,missing\r\n",
               "id,value\r\na,one\r\na,two\r\n", "id,value\r\na\r\n",
               "id,value\r\na,b,c\r\n", "id,value\r\n\r\n",
               'id,value\r\na,"unterminated', 'id,value\r\na,b"c\r\n',
               'id,value\r\na,"b"junk\r\n', 'id,value\r\na, "b"\r\n',
               "id,value\r\na,b\n", "id,value\r\na,b\r", b"id,value\r\na,\xff"]
        for source in bad:
            with self.subTest(source=source), self.assertRaises(ContractError) as error:
                decode(source)
            self.assertTrue(str(error.exception))
        with self.assertRaises(ContractError):
            decode("id,value\r\nvalid,first\r\nbroken")

    def test_record_validation(self):
        for rows in [[{"id": "", "value": "x"}], [{"id": "x"}],
                     [{"id": "x", "value": 1}], [{"id": "x", "value": "\ud800"}],
                     [{"id": "\udfff", "value": "x"}],
                     [{"id": "x", "value": "v", "extra": "x"}], [None]]:
            with self.subTest(rows=rows), self.assertRaises(ContractError):
                encode(rows)
        with self.assertRaises(ContractError):
            decode("id,value\r\na,\ud800")

    def test_no_normalization_or_trimming(self):
        rows = [{"id": " ", "value": " \u00e9 "}, {"id": "e\u0301", "value": "e\u0301"}]
        self.assertEqual(decode(encode(rows)), rows)

    def test_isolation(self):
        self.assertTrue(settings.default.derandomize)
        self.assertEqual(settings.default.max_examples, 100)
        self.assertIsNone(settings.default.database)
        self.assertIsNone(settings.default.deadline)
        with self.assertRaisesRegex(PermissionError, "offline"):
            socket.create_connection(("127.0.0.1", 9))
        with self.assertRaisesRegex(PermissionError, "offline"):
            socket.socket()
        with self.assertRaisesRegex(PermissionError, "offline"):
            socket.getaddrinfo("example.invalid", 443)


def mutant_suite():
    """Disposable test-only mutation; patch is always removed after this suite."""
    def omit_quoting(rows):
        return ("id,value\r\n" + "".join(
            row["id"] + "," + row["value"] + "\r\n" for row in rows)).encode("utf-8")

    with patch(__name__ + ".encode", omit_quoting):
        return unittest.TextTestRunner(verbosity=2).run(
            unittest.TestSuite([ContractTests("test_comma_contract")]))
