# Network Failure Recovery Simulator

**Data Structures and Algorithms II · Case Study 154**

Explore what happens when a cable fails in a campus network. The simulator models devices and two-way cables as an undirected graph. After each change, it shows which devices can still reach each other through working cables and how many connected components remain.

[Open the live simulator](https://network-failure-recovery-simulator-ivory.vercel.app/) · [Read the case study analysis](CASE_STUDY_ANALYSIS.md)

## Try the dashboard

1. Choose **Campus backbone**, **Branch network**, or **Ring network**.
2. In **Campus backbone**, select the cable between **Main Router** and **East Router** and click **Fail link**. The network splits into two connected components.
3. Choose **Library** and **Hostel** in the connectivity check. They are disconnected while the cable is down. Click **Restore** and run the check again to see them reconnect.
4. Switch to **Ring network** and fail any one cable. The remaining cables still give every device a path to the other devices, so the component count stays at one.

Under **Algorithm comparison**, click **Run benchmark** to replay the same failure logs with both algorithms and compare their runtimes.

## Run locally

Use Python 3.12 or later. The local server and algorithms use the Python standard library.

```bash
git clone https://github.com/shubhsaraswat1414-lgtm/network-failure-recovery-simulator.git
cd network-failure-recovery-simulator
python3 web_server.py
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). To choose another port, run `python3 web_server.py --port 8080`.

## Run a scenario in the terminal

```bash
python3 simulator.py
python3 simulator.py --algorithm dsu
```

Both commands run the built-in demo. To try a repair, save the example below as `scenario.txt` and run `python3 simulator.py scenario.txt`.

```text
DEVICES A B C
LINK AB A B
LINK BC B C
FAIL BC
CONNECTED A C
COUNT
RESTORE BC
CONNECTED A C
COUNT
```

After `FAIL BC`, the connectivity answer is **No** and the component count is **2**. After `RESTORE BC`, the answer is **Yes** and the count is **1**. Use BFS for scenarios with `RESTORE`. For a failure-only file, run `python3 simulator.py --algorithm dsu scenario.txt` to use reverse DSU.

## How the algorithms work

| Algorithm | Approach | Time complexity |
| --- | --- | --- |
| Breadth-first search (BFS) | Traverses working links and labels each connected component. The CLI recalculates these labels after each effective failure or repair. | `O(V + E)` per rebuild. Once labels are ready, each CLI connectivity or count query takes `O(1)`. |
| Reverse disjoint set union (DSU) | Starts with the links that survive a complete failure log. It walks backward, adding each failed link back with a union and answering queries along the way. | `O(α(V))` amortized per union or connectivity query, `O(1)` per count query. |

`V` is the number of devices and `E` is the number of links, used here as an upper bound on working links. `α(V)` is the inverse Ackermann function, which grows very slowly. The [case study analysis](CASE_STUDY_ANALYSIS.md#complexity-and-data-structures) gives the full time and space bounds across an event log.

## Tests and benchmark

```bash
python3 -m unittest -v
python3 benchmark.py
```

The tests cover alternate paths, repairs, parallel cables, invalid events, and agreement between BFS and DSU on generated failure logs. The benchmark runs four scenarios and reports median runtimes over five runs. The DSU total includes its setup time. The terminal benchmark also reports BFS neighbor checks and DSU union calls.

## Project layout

| Path | Contents |
| --- | --- |
| [`simulator.py`](simulator.py) | Graph model, BFS, reverse DSU, and the scenario CLI |
| [`web_server.py`](web_server.py) | Local HTTP server and shared API logic |
| [`web_topologies.json`](web_topologies.json) | Dashboard presets and device positions |
| [`website/dist/`](website/dist/) | Dashboard HTML, CSS, and JavaScript |
| [`api/`](api/) | Vercel Python endpoints for simulation and benchmarking |
| [`benchmark.py`](benchmark.py) and [`test_simulator.py`](test_simulator.py) | Runtime comparisons and algorithm tests |
| [`vercel.json`](vercel.json) | Deployment settings for the dashboard and its API |

## Deployment

Vercel serves the dashboard from `website/dist/`. The frontend uses `POST /api/simulate` for network actions and `GET /api/benchmark` for runtime comparisons. The local Python server exposes the same endpoints.
