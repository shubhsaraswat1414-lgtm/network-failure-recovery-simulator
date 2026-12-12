import random
import unittest

from simulator import DEMO, Network, parse_scenario, simulate_bfs, simulate_dsu


class SimulatorTests(unittest.TestCase):
    def check_both(self, network, events, expected):
        self.assertEqual(list(simulate_bfs(network, events)), expected)
        self.assertEqual(simulate_dsu(network, events), expected)

    def test_demo(self):
        network, events = parse_scenario(DEMO)
        self.check_both(network, events, [False, 2])

    def test_empty_and_single_device(self):
        self.check_both(Network([], []), [("COUNT",)], [0])
        self.check_both(Network(["A"], []), [("COUNT",), ("CONNECTED", "A", "A")], [1, True])

    def test_alternate_path_and_repeated_failure(self):
        network = Network("ABCD", [("AB", "A", "B"), ("AC", "A", "C"), ("BC", "B", "C")])
        events = [
            ("COUNT",), ("FAIL", "AB"), ("CONNECTED", "A", "B"),
            ("FAIL", "AC"), ("COUNT",), ("FAIL", "AC"), ("COUNT",),
            ("FAIL", "BC"), ("COUNT",),
        ]
        self.check_both(network, events, [2, True, 3, 3, 4])

    def test_parallel_links(self):
        network = Network("AB", [("first", "A", "B"), ("second", "A", "B")])
        events = [("FAIL", "first"), ("COUNT",), ("FAIL", "second"), ("COUNT",)]
        self.check_both(network, events, [1, 2])

    def test_restoration_order(self):
        network = Network("ABC", [("AB", "A", "B"), ("BC", "B", "C")])
        failures = [("FAIL", "AB"), ("FAIL", "BC")]
        for first, second, expected in [("AB", "BC", True), ("BC", "AB", False)]:
            events = failures + [
                ("COUNT",), ("RESTORE", first), ("CONNECTED", "A", "B"),
                ("COUNT",), ("RESTORE", second), ("RESTORE", second), ("COUNT",),
            ]
            with self.subTest(first=first):
                self.assertEqual(list(simulate_bfs(network, events)), [3, expected, 2, 1])
                with self.assertRaisesRegex(ValueError, "RESTORE"):
                    simulate_dsu(network, events)

    def test_invalid_events(self):
        network = Network("A", [])
        for run in (simulate_bfs, simulate_dsu):
            for event in [("FAIL", "missing"), ("CONNECTED", "A", "B"), ("COUNT", "A")]:
                with self.subTest(algorithm=run.__name__, event=event):
                    with self.assertRaises(ValueError):
                        list(run(network, [event]))

    def test_invalid_network(self):
        with self.assertRaisesRegex(ValueError, "Duplicate link ID"):
            Network("AB", [("link", "A", "B"), ("link", "A", "B")])
        with self.assertRaisesRegex(ValueError, "Unknown device"):
            Network("A", [("link", "A", "B")])

    def test_random_failure_logs(self):
        rng = random.Random(154)
        devices = "ABCDE"
        for case in range(30):
            links = [(str(index), *rng.sample(devices, 2)) for index in range(6)]
            network = Network(devices, links)
            events = [("COUNT",)]
            for _ in range(10):
                events.extend([
                    ("FAIL", rng.choice(links)[0]),
                    ("CONNECTED", *rng.sample(devices, 2)),
                    ("COUNT",),
                ])
            with self.subTest(case=case):
                self.assertEqual(simulate_dsu(network, events), list(simulate_bfs(network, events)))


if __name__ == "__main__":
    unittest.main()
