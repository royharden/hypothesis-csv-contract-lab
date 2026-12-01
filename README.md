# Hypothesis CSV contract lab

A small Python library for two-column UTF-8 CSV, with a property-based test suite built around Hypothesis. The lab processes synthetic records in memory and originated in Roy Harden’s Open Source Impact studies.

## Use the contract

Copy csv_contract.py into a Python 3.11+ project. The library uses the standard library.

~~~python
from csv_contract import decode, encode

data = encode([
    {"id": "b", "value": "hello, world"},
    {"id": "a", "value": "first line\nsecond line"},
])
assert decode(data)[0] == {"id": "a", "value": "first line\nsecond line"}
~~~

Each record has exactly two text fields, id and value. IDs must be nonempty and unique. Both functions sort records by ID using Python’s Unicode code-point ordering. Whitespace-only IDs are valid, and values retain their exact text. Text containing surrogate code points is invalid. encode returns UTF-8 bytes. decode accepts text, bytes, bytearray, or memoryview. Invalid input raises ContractError, a ValueError, before either function returns a result.

The exact header is id,value. It cannot be quoted or reordered and has no byte order mark. The writer uses minimal quoting and emits CRLF after each record. The reader accepts EOF after a complete final record, including a header-only input. A comma separates fields. Quoted fields may contain commas and any newline sequence, and two consecutive quotes within a quoted field encode one literal quote. The reader rejects bare CR or LF at record boundaries, malformed quotes, blank records and incorrect column counts.

## Run the checks

Use a Python 3.11+ virtual environment. Install the pinned test dependencies, then run the suite.

~~~console
python -m pip install -r requirements-test.txt
python -B run_offline.py
~~~

A passing suite covers Unicode round trips, stable byte output across permutations, duplicate IDs, exact quoting, malformed inputs and the runner’s network guard. The generated examples use a deterministic profile with 100 cases per property, no example database and no deadline. To see an independent expected-byte assertion catch an intentionally unquoted comma, run python -B run_offline.py --mutant. That demonstration exits 1 with one assertion failure and changes only an in-memory test binding. The normal suite should exit 0.

Dependency setup can download packages. The runner starts a fresh Python child with temporary state, an allowlisted environment and a Python audit hook that blocks socket operations. This guard applies to the Python test process.

## Dependency provenance

The historical lab tested a local source build of Hypothesis 6.170.13 from release tag v6.170.13 at commit 5e93693373ff843f2e94c1b4809f34da1456c624. To reproduce the source-build setup, check out that commit in a separate Hypothesis source directory and install its hypothesis subdirectory into your virtual environment. The pinned source build uses Rust. The requirements file instead installs the corresponding packaged release and pins the historical sortedcontainers version.

The dependency is [Hypothesis 6.170.13](https://pypi.org/project/hypothesis/6.170.13/), published by HypothesisWorks under MPL-2.0 with file-level exceptions. [Pinned source and license](https://github.com/HypothesisWorks/hypothesis/blob/5e93693373ff843f2e94c1b4809f34da1456c624/hypothesis/LICENSE.txt)

The resolved transitive dependency is [Sorted Containers 2.4.0](https://pypi.org/project/sortedcontainers/2.4.0/) by Grant Jenks, under Apache-2.0. The lab hosts its own source and uses Hypothesis through its public test API.
