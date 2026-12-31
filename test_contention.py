"""Exercise both ledger variants on a real SQLite WAL database, without a provider call."""
import importlib.util
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from contextlib import closing
from pathlib import Path

import sys

MODULES = tuple(Path(path).resolve() for path in sys.argv[1:])
if not MODULES or any(not path.is_file() for path in MODULES):
    raise SystemExit("Usage: python test_contention.py PATH_TO_BINDING.py [ANOTHER_BINDING.py]")
A, B = 'chatgpt:account-a', 'chatgpt:account-b'


def load(path):
    spec = importlib.util.spec_from_file_location('ledger_fixture', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def admit(ledger, endpoint, session_id, messages=()):
    return ledger.check(endpoint=endpoint, provider=endpoint.split(':')[1],
                        session_id=session_id, messages=messages)


class LedgerContention(unittest.TestCase):
    def test_known_replay_with_fresh_client_does_not_wait_for_writer(self):
        for path in MODULES:
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                module = load(path)
                database = Path(directory) / 'ledger.sqlite3'
                first_client = module.Ledger(database)
                reply = {'role': 'assistant', 'content': 'Previously indexed original output. ' * 5}
                self.assertEqual(admit(first_client, A, 'original'), 'new')
                first_client.record_response(endpoint=A, message=reply)
                with closing(sqlite3.connect(database, isolation_level=None)) as writer:
                    writer.execute('BEGIN IMMEDIATE')
                    with ThreadPoolExecutor(max_workers=1) as executor:
                        replay = executor.submit(admit, module.Ledger(database), A, 'original', [reply])
                        try:
                            self.assertEqual(replay.result(timeout=1), 'bound')
                        except TimeoutError:
                            self.fail('an already bound, fully indexed replay needed the SQLite writer lock')
                        finally:
                            writer.execute('ROLLBACK')
                with self.assertRaises(module.BindingRefused):
                    admit(module.Ledger(database), B, 'original', [reply])

    def test_unindexed_history_is_indexed_and_foreign_replay_still_rejected(self):
        for path in MODULES:
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                module = load(path)
                database = Path(directory) / 'ledger.sqlite3'
                ledger = module.Ledger(database)
                reply = {'role': 'assistant', 'content': 'Synthetic previously unseen assistant response. ' * 5}
                self.assertEqual(admit(ledger, A, 'original'), 'new')
                self.assertEqual(admit(module.Ledger(database), A, 'original', [reply]), 'bound')
                with closing(sqlite3.connect(database)) as reader:
                    self.assertEqual(reader.execute('SELECT count(*) FROM messages').fetchone(), (1,))
                    self.assertGreater(reader.execute('SELECT count(*) FROM chunks').fetchone()[0], 0)
                with self.assertRaises(module.BindingRefused):
                    admit(module.Ledger(database), B, 'other', [reply])

    def test_missing_ledger_schema_or_corruption_does_not_admit(self):
        for path in MODULES:
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                module = load(path)
                db = Path(directory) / 'ledger.sqlite3'
                db.touch(mode=0o600)
                db.write_bytes(b'not a database' * 16)
                db.chmod(0o600)  # Dataset ACLs can widen file creation modes.
                with self.assertRaises(module.BindingRefused) as refusal:
                    admit(module.Ledger(db), A, 'any')
                self.assertEqual(refusal.exception.code, 'ledger_error')


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0], "-v"])
