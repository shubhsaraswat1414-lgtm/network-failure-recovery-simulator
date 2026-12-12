"""Serve the dashboard and run its BFS and DSU algorithms in Python."""

import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

from benchmark import SCENARIOS, make_scenario, measure
from simulator import Network, bfs_components


ROOT = Path(__file__).resolve().parent
TOPOLOGIES = json.loads((ROOT / "web_topologies.json").read_text(encoding="utf-8"))


def validate_indexes(values, limit):
    if not isinstance(values, list):
        raise ValueError("Invalid device or link index.")
    for index in values:
        if type(index) is not int or index < 0 or index >= limit:
            raise ValueError("Invalid device or link index.")


def simulate(payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected a simulation request.")
    scenario = payload.get("scenario")
    action = payload.get("action")
    if not isinstance(scenario, str) or scenario not in TOPOLOGIES:
        raise ValueError("Unknown topology.")
    if action not in ("reset", "fail", "restore", "query"):
        raise ValueError("Unknown action.")

    topology = TOPOLOGIES[scenario]
    links = topology["links"]
    devices = range(len(topology["devices"]))
    network_links = []
    for index, (first, second) in enumerate(links):
        network_links.append((index, first, second))
    network = Network(devices, network_links)
    failed = [] if action == "reset" else payload.get("failed", [])
    validate_indexes(failed, len(links))
    failed = set(failed)
    if action in ("fail", "restore"):
        link = payload.get("link")
        validate_indexes([link], len(links))
        if action == "fail":
            failed.add(link)
        else:
            failed.discard(link)

    # Run BFS on all working cables.
    active = set(network.links) - failed
    labels, count = bfs_components(network, active)
    query = payload.get("query")
    connected = None
    if query is not None:
        validate_indexes(query, len(devices))
        if len(query) != 2:
            raise ValueError("Select two devices.")
        first, second = query
        connected = labels[first] == labels[second]

    device_labels = []
    for device in devices:
        device_labels.append(labels[device])

    return {
        "scenario": scenario, "topology": topology, "active": sorted(active),
        "failed": sorted(failed), "labels": device_labels,
        "count": count, "connected": connected,
    }


def benchmark_results():
    results = []
    for devices, failures in SCENARIOS:
        network, events = make_scenario(devices, failures)
        bfs_ms, dsu_ms, prep_ms = measure(network, events)
        results.append({
            "devices": devices, "links": len(network.links), "failures": failures,
            "bfs_ms": bfs_ms, "dsu_ms": dsu_ms, "prep_ms": prep_ms,
        })
    return results


class APIHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        content = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def handle_benchmark(self):
        try:
            self.send_json(benchmark_results())
        except RuntimeError as error:
            self.send_json({"error": str(error)}, 500)

    def handle_simulation(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("Invalid request length.")
            payload = json.loads(self.rfile.read(size))
            result = simulate(payload)
        except ValueError as error:
            self.send_json({"error": str(error)}, 400)
            return
        self.send_json(result)


class DashboardHandler(APIHandler, SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/benchmark":
            self.handle_benchmark()
        else:
            super().do_GET()

    def do_POST(self):
        if self.path == "/api/simulate":
            self.handle_simulation()
        else:
            self.send_json({"error": "Unknown endpoint."}, 404)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    handler = partial(DashboardHandler, directory=ROOT / "website" / "dist")
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"Open http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
