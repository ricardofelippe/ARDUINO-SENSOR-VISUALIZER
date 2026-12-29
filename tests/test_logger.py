import csv
import os
import re
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from logger import FIELDS, Logger  # noqa: E402

NAME_RE = re.compile(r"^\d{8}_\d{6}(_\d+)?\.csv$")


def reading(ts):
    return {
        "timestamp_ms": ts,
        "temperature_c": 23.5,
        "humidity_pct": 55.0,
        "lux": 400,
    }


def wait_until(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


class LoggerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = os.path.join(self._tmp.name, "nested", "logs")  # not created
        self.logger = Logger(self.dir)
        self.addCleanup(self.logger.close)

    def files(self):
        return sorted(os.listdir(self.dir)) if os.path.isdir(self.dir) else []

    def test_creates_directory_file_name_and_header(self):
        self.assertFalse(os.path.exists(self.dir))
        self.logger.client_connected()
        self.assertTrue(wait_until(lambda: len(self.files()) == 1))
        name = self.files()[0]
        self.assertRegex(name, NAME_RE)
        self.logger.client_disconnected()
        self.logger.close()
        rows = read_csv(os.path.join(self.dir, name))
        self.assertEqual(rows, [list(FIELDS)])

    def test_header_text(self):
        self.assertEqual(
            ",".join(FIELDS), "timestamp_ms,temperature_c,humidity_pct,lux"
        )

    def test_no_client_means_no_writes(self):
        self.logger.log(reading(1000))
        self.logger.close()
        self.assertEqual(self.files(), [])

    def test_rows_are_written_in_order(self):
        self.logger.client_connected()
        for i in range(1, 4):
            self.logger.log(reading(i * 1000))
        self.logger.client_disconnected()
        self.logger.close()
        rows = read_csv(os.path.join(self.dir, self.files()[0]))
        self.assertEqual([r[0] for r in rows[1:]], ["1000", "2000", "3000"])
        self.assertEqual(rows[1], ["1000", "23.5", "55.0", "400"])

    def test_multiple_clients_share_one_file_until_last_leaves(self):
        self.logger.client_connected()
        self.logger.client_connected()
        self.logger.log(reading(1000))
        self.logger.client_disconnected()
        self.logger.log(reading(2000))  # still one client: must be kept
        self.logger.client_disconnected()
        self.logger.log(reading(3000))  # nobody connected: must be ignored
        self.logger.close()
        self.assertEqual(len(self.files()), 1)
        rows = read_csv(os.path.join(self.dir, self.files()[0]))
        self.assertEqual([r[0] for r in rows[1:]], ["1000", "2000"])

    def test_reconnect_creates_new_file_without_overwriting(self):
        for ts in (1000, 2000):
            self.logger.client_connected()
            self.logger.log(reading(ts))
            self.logger.client_disconnected()
        self.logger.close()
        files = self.files()
        self.assertEqual(len(files), 2)  # even within the same second
        self.assertTrue(all(NAME_RE.match(f) for f in files))
        firsts = sorted(read_csv(os.path.join(self.dir, f))[1][0] for f in files)
        self.assertEqual(firsts, ["1000", "2000"])

    def test_extra_disconnect_is_harmless(self):
        self.logger.client_disconnected()
        self.logger.client_connected()
        self.logger.log(reading(1000))
        self.logger.close()
        self.assertEqual(len(self.files()), 1)

    def test_io_error_does_not_raise_into_caller(self):
        # make the "directory" a regular file so makedirs/open fails
        os.makedirs(os.path.dirname(self.dir))
        with open(self.dir, "w") as f:
            f.write("x")
        self.logger.client_connected()
        self.logger.log(reading(1000))
        self.logger.client_disconnected()
        self.logger.close()  # must not raise

    def test_log_does_not_block_when_writer_is_slow(self):
        self.logger.client_connected()
        original = self.logger._write_row

        def slow(row):
            time.sleep(0.2)
            original(row)

        self.logger._write_row = slow
        start = time.time()
        for i in range(20):
            self.logger.log(reading(i))
        self.assertLess(time.time() - start, 0.5)
        self.logger._write_row = original


if __name__ == "__main__":
    unittest.main()
