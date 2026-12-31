# Contributing

Keep patches narrowly scoped. Do not include account identifiers, transcripts, SQLite files, routes, or credentials. Use synthetic data in tests.

For a behavioral change, run `python test_contention.py /path/to/binding.py` against each compatible plugin variant before and after applying the change. The repository does not ship the original private plugin, so CI checks the patch and test syntax rather than claiming to have exercised a live provider.
