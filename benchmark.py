"""Compare BFS and reverse DSU on reproducible failure logs."""

import platform
import random
from statistics import median
from time import perf_counter

from simulator import Network, answer_dsu, prepare_dsu, simulate_bfs


# Reproducible scenarios, measured over five runs.
SEED = 154
REPEATS = 5
SCENARIOS = [(100, 0), (100, 20), (400, 100), (1000, 300)]


def make_scenario(device_count, failure_count):
    rng = random.Random(SEED)
    devices = []
    for index in range(device_count):
        devices.append(str(index))

    # Build a chain, then add extra connections.
    links = []
    for index in range(device_count - 1):
        links.append((f"chain-{index}", devices[index], devices[index + 1]))

    for index in range(device_count):
        first, second = rng.sample(devices, 2)
        links.append((f"extra-{index}", first, second))

    events = [("COUNT",)]
    for link_id, first, second in rng.sample(links, failure_count):
        events.extend([("FAIL", link_id), ("COUNT",), ("CONNECTED", first, second)])
    return Network(devices, links), events


def measure(network, events):
    bfs_times = []
    dsu_times = []
    preparation_times = []
    for _ in range(REPEATS):
        start = perf_counter()
        bfs_answers = list(simulate_bfs(network, events))
        bfs_times.append(perf_counter() - start)

        # Include DSU setup time in the total.
        start = perf_counter()
        groups, timeline = prepare_dsu(network, events)
        preparation_times.append(perf_counter() - start)
        dsu_answers = answer_dsu(network, groups, timeline)
        dsu_times.append(perf_counter() - start)

        if bfs_answers != dsu_answers:
            raise RuntimeError("BFS and DSU produced different answers.")

    # Median execution times in milliseconds.
    bfs_ms = median(bfs_times) * 1000
    dsu_ms = median(dsu_times) * 1000
    prep_ms = median(preparation_times) * 1000
    return bfs_ms, dsu_ms, prep_ms


def count_operations(network, events):
    active_links = set(network.links)
    # An undirected link appears twice in the adjacency list.
    bfs_neighbor_checks = 2 * len(active_links)
    effective_failures = 0
    for command, arguments in network.checked_events(events):
        if command == "RESTORE":
            raise ValueError("The comparison uses failure-only logs.")
        if command == "FAIL" and arguments[0] in active_links:
            active_links.remove(arguments[0])
            effective_failures += 1
            bfs_neighbor_checks += 2 * len(active_links)
    return bfs_neighbor_checks, len(active_links) + effective_failures


def main():
    print(f"Python {platform.python_version()} | {platform.system()} {platform.release()} | {platform.machine()}")
    print(f"Median of {REPEATS} runs in milliseconds | seed {SEED}")
    print("Devices  Links  Failures  Queries     BFS ms    DSU ms  DSU prep ms  BFS checks  DSU unions  Answers")
    for device_count, failure_count in SCENARIOS:
        network, events = make_scenario(device_count, failure_count)
        bfs_ms, dsu_ms, prep_ms = measure(network, events)
        query_count = len(events) - failure_count
        checks, unions = count_operations(network, events)
        print(f"{device_count:7}  {len(network.links):5}  {failure_count:8}  {query_count:7}"
              f"  {bfs_ms:9.3f}  {dsu_ms:8.3f}  {prep_ms:11.3f}"
              f"  {checks:10,}  {unions:10,}  Match")


if __name__ == "__main__":
    main()
