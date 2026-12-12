"""Network Failure Recovery Simulator: BFS and Reverse DSU."""
import argparse
from collections import deque
from pathlib import Path

# BFS: find and label every connected component.
def bfs(graph):
    visited = set()
    labels = {}
    count = 0
    for start in graph:
        if start not in visited:
            count += 1
            queue = deque([start])
            visited.add(start)
            labels[start] = count
            while queue:
                node = queue.popleft()
                for neighbor in graph[node]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        labels[neighbor] = count
                        queue.append(neighbor)
    return labels, count

# Build the adjacency list using working cables only.
def make_graph(devices, links, active_links):
    graph = {}
    for device in devices:
        graph[device] = []
    for link_id in active_links:
        first, second = links[link_id]
        graph[first].append(second)
        graph[second].append(first)
    return graph

def bfs_components(network, active_links):
    return bfs(make_graph(network.devices, network.links, active_links))

# Live BFS: recalculate only after an actual failure or repair.
def simulate_bfs(network, events):
    active = set(network.links)
    labels, count = bfs_components(network, active)
    for command, args in network.checked_events(events):
        if command == "CONNECTED":
            yield labels[args[0]] == labels[args[1]]
        elif command == "COUNT":
            yield count
        elif command == "FAIL" and args[0] in active:
            active.remove(args[0])
            labels, count = bfs_components(network, active)
        elif command == "RESTORE" and args[0] not in active:
            active.add(args[0])
            labels, count = bfs_components(network, active)

# Find the root of a group, shortening the parent path.
def find(parent, node):
    while parent[node] != node:
        old_parent = parent[node]
        parent[node] = parent[old_parent]
        node = parent[node]
    return node

# Union: attach the smaller group to the larger group.
def union(parent, size, first, second):
    root1 = find(parent, first)
    root2 = find(parent, second)
    if root1 == root2:
        return False
    if size[root1] < size[root2]:
        root1, root2 = root2, root1
    parent[root2] = root1
    size[root1] += size[root2]
    return True

class DSU:
    def __init__(self, devices):
        self.parent = {}
        self.size = {}
        for device in devices:
            self.parent[device] = device
            self.size[device] = 1
        self.count = len(self.parent)

    def find(self, device):
        return find(self.parent, device)

    def union(self, first, second):
        if union(self.parent, self.size, first, second):
            self.count -= 1

# Reverse DSU step 1: find all cables surviving the failure log.
def prepare_dsu(network, events):
    active = set(network.links)
    timeline = []
    for command, args in network.checked_events(events):
        if command == "RESTORE":
            raise ValueError("Use BFS for scenarios with RESTORE events.")
        if command == "FAIL":
            if args[0] not in active:
                continue  # Ignore duplicate failures.
            active.remove(args[0])
        timeline.append((command, args))
    groups = DSU(network.devices)
    for link_id in active:
        first, second = network.links[link_id]
        groups.union(first, second)
    return groups, timeline

# Reverse DSU step 2: undo failures and answer queries backward.
def answer_dsu(network, groups, timeline):
    answers = []
    for command, args in reversed(timeline):
        if command == "FAIL":
            first, second = network.links[args[0]]
            groups.union(first, second)
        elif command == "CONNECTED":
            answers.append(groups.find(args[0]) == groups.find(args[1]))
        elif command == "COUNT":
            answers.append(groups.count)
    answers.reverse()
    return answers

def simulate_dsu(network, events):
    groups, timeline = prepare_dsu(network, events)
    return answer_dsu(network, groups, timeline)

# Support code: store devices and cables and validate input.
class Network:
    def __init__(self, devices, links):
        self.devices = tuple(devices)
        self.device_set = set(self.devices)
        if len(self.devices) != len(self.device_set):
            raise ValueError("Device names must be unique.")
        self.links = {}
        for link_id, first, second in links:
            if link_id in self.links:
                raise ValueError(f"Duplicate link ID: {link_id}")
            self.check_devices(first, second)
            self.links[link_id] = (first, second)

    def check_devices(self, *devices):
        for device in devices:
            if device not in self.device_set:
                raise ValueError(f"Unknown device: {device}")

    def checked_events(self, events):
        counts = {"FAIL": 1, "RESTORE": 1, "CONNECTED": 2, "COUNT": 0}
        for event in events:
            if not event:
                raise ValueError("Event is empty.")
            command = event[0]
            args = list(event[1:])
            if command not in counts:
                raise ValueError(f"Unknown command: {command}")
            if len(args) != counts[command]:
                raise ValueError(f"Invalid event: {event}")
            if command in ("FAIL", "RESTORE") and args[0] not in self.links:
                raise ValueError(f"Unknown link: {args[0]}")
            if command == "CONNECTED":
                self.check_devices(args[0], args[1])
            yield command, args

DEMO = """DEVICES A B C
LINK AB A B
LINK BC B C
FAIL BC
CONNECTED A C
COUNT
"""

# Convert text input into a network and event list.
def parse_scenario(scenario):
    lines = []
    for line in scenario.splitlines():
        words = line.split("#", 1)[0].split()
        if words:
            lines.append(words)
    if not lines or lines[0][0] != "DEVICES":
        raise ValueError("Start with a DEVICES line, for example DEVICES A B C.")
    links = []
    events = []
    for line in lines[1:]:
        if line[0] == "LINK":
            if len(line) != 4 or events:
                raise ValueError("Put all LINK id device device lines before events.")
            links.append(line[1:])
        else:
            events.append(tuple(line))
    return Network(lines[0][1:], links), events

# Terminal demonstration and custom scenario runner.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path, nargs="?", help="scenario text file")
    parser.add_argument("--algorithm", choices=("bfs", "dsu"), default="bfs")
    args = parser.parse_args()
    try:
        scenario = args.scenario.read_text(encoding="utf-8") if args.scenario else DEMO
        network, events = parse_scenario(scenario)
        if args.algorithm == "bfs":
            answers = iter(list(simulate_bfs(network, events)))
        else:
            answers = iter(simulate_dsu(network, events))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    for command, *args in events:
        if command == "CONNECTED":
            result = "Yes" if next(answers) else "No"
            print(f"Can {args[0]} reach {args[1]}? {result}")
        elif command == "COUNT":
            print(f"Connected groups: {next(answers)}")
        else:
            first, second = network.links[args[0]]
            label = "Failure" if command == "FAIL" else "Restoration"
            print(f"{label} event: {args[0]} ({first}–{second})")

if __name__ == "__main__":
    main()
