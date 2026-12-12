# Network Failure Recovery Simulator Analysis

**DSA II · Case Study 154**

A campus device can still communicate after a cable failure if an alternate path of working cables connects it to the destination. The simulator reports whether two devices can reach each other and how many connected groups remain. The measurements favor reverse disjoint set union (DSU) for substantial failure logs known in advance. Breadth-first search (BFS) supports live changes and repairs.

## Problem Model and Input Rules

Model each device as a vertex and each two-way cable as an edge in an unweighted graph. An active link can carry traffic in both directions. An isolated device is a component of size one. Unique link IDs distinguish parallel cables. Self-loops are allowed and leave component membership unchanged.

A scenario begins with a `DEVICES` line listing unique space-separated names, followed by `LINK id device1 device2` entries. Each link starts active. The scenario then contains these events:

| Event | Meaning and result |
|---|---|
| `FAIL id` | Take the specified cable offline. Repeated failures leave it offline. |
| `RESTORE id` | Bring the cable back online in BFS mode. Repeated repairs leave it online. |
| `CONNECTED A B` | Return Yes when an active path connects A and B, otherwise return No. A device can reach itself. |
| `COUNT` | Return the number of connected components. An empty network has zero components. |

Unknown devices and link IDs, duplicate records with the same ID, duplicate device names, and malformed commands are rejected. BFS can consume events in order as they arrive. Reverse DSU requires a complete failure-only event log. The command-line reader loads the scenario file into memory. The benchmark covers up to 1,000 devices, 1,999 links, and 901 events per scenario.

## Algorithms and Correctness

**BFS pseudocode**

1. Build an adjacency list from the active links and start with every device unlabelled.
2. For each unlabelled device, start a BFS using a queue. Assign one new component label to every device this traversal reaches.
3. After each effective failure or repair, rebuild the labels. Answer connectivity queries by comparing labels and count queries by returning the number of labels used.

**Reverse DSU pseudocode**

1. Scan events forward to identify surviving links and remember which failures changed a link's state.
2. Start with each device in its own set and union all surviving links.
3. Walk backward through the log. Record each query answer. Undo each effective failure by unioning its endpoints.
4. Reverse the saved answers to put them in the original query order.

**Correctness rules**

1. **One label per device.** BFS labels a device when it enters the queue. Every queued device is reachable through active links from that traversal's starting device. Every reachable device is eventually discovered, so one traversal labels exactly one component.
2. **Only a merge reduces the DSU component count.** The count starts at the number of devices. A union reduces it by one when the two endpoints have different roots. A redundant link joins devices already in the same group.
3. **The reverse state matches the original timeline.** At the end of the forward log, the surviving links describe exactly the final graph. When moving backward, each effective failure adds back the link removed at that step. A duplicate failure adds nothing because it changed nothing. This preserves the correct groups at every query.
4. **Only the specified link changes.** If two link IDs connect the same devices, failing one leaves the other available.

## Complexity and Data Structures

Let V be the number of devices, E the number of stored links, T the number of events, F the number of effective link-state changes, and Q the number of query answers. One BFS rebuild processes all devices and all currently active links. An adjacency list stores only the links present in the graph and allows BFS to visit a device's neighbors directly. The queue uses a Python deque for constant-time removal from the front.

| Measure | BFS | Reverse DSU |
|---|---|---|
| Setup | O(V + E) for the initial graph | O(V + E + T + S α(V)) to scan the log and union the S surviving links |
| Work after setup | O(V + E) worst case per effective change | Amortized O(α(V)) per union |
| Query cost | O(1) for either query once labels exist | O(1) for a count, amortized O(α(V)) for a connectivity query |
| Total upper bound | O((F + 1)(V + E) + T) | O(V + E + T + (E + Q) α(V)) |
| Auxiliary space | O(V + E) for the streaming algorithm | O(V + E + T) for active links, DSU state, timeline, and answers |

The inverse Ackermann function α(V) grows very slowly. Union by size and path shortening keep DSU operations efficient. Both command-line modes also hold the parsed input and printed answers in memory.

## Validation

Run `python3 -B -m unittest -v`. All eight tests passed, including hand-worked cases and 30 reproducible small random logs checked by both implementations.

```text
Figure 1. Three-device network before and after a bridge failure

Before failure    A ── B ── C      Groups: {A, B, C}
After B–C fails   A ── B    C      Groups: {A, B} and {C}
```

| Case | Expected result |
|---|---|
| Three-device bridge failure | A cannot reach C and the component count is 2. |
| Empty and single-device graphs | Counts are 0 and 1 respectively. The single device reaches itself. |
| Triangle plus an isolated device | The graph starts with 2 components. The first triangle cable failure preserves its alternate path. |
| Repeated failures and all links down | A repeated failure leaves the count unchanged. With all links down, every device forms its own component. |
| Parallel cables | Failing the first cable keeps the devices connected. Failing the second separates them. |
| Repair order | After both cables in A–B–C fail, repairing A–B first connects A to B. Repairing B–C first leaves A isolated at that step. Both orders finish with one group. |
| Invalid input | Unknown IDs and malformed commands raise a validation error. |

## Experimental Results

Run `python3 -B benchmark.py` to reproduce the workloads. This run used Python 3.13.7 on Darwin 27.3.0, arm64. Each row is the median of five runs with seed 154. The generator starts with a chain, adds extra cables, and samples distinct failures. An initial count query is followed by two queries per failure. Timings cover the algorithms, including DSU setup. Input generation and operation counting are outside the timer.

| Devices | Links | Failures | Queries | BFS ms | DSU ms | DSU setup ms | BFS neighbor checks | DSU union calls | Answers |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---|
| 100 | 199 | 0 | 1 | 0.043 | 0.070 | 0.069 | 398 | 199 | Match |
| 100 | 199 | 20 | 41 | 0.542 | 0.086 | 0.074 | 7,938 | 199 | Match |
| 400 | 799 | 100 | 201 | 10.937 | 0.375 | 0.317 | 151,298 | 799 | Match |
| 1,000 | 1,999 | 300 | 601 | 88.130 | 1.047 | 0.874 | 1,113,098 | 1,999 | Match |

Each BFS rebuild reads two adjacency entries per active link because the graph is undirected. DSU tries one union per link, either during setup or when undoing the link's failure. These counts describe different operations with different costs.

At 100 devices and zero failures, BFS performed one traversal and finished sooner. With the same network size and 20 failures, DSU finished sooner because BFS rebuilt the components after each failure. At 1,000 devices and 300 failures, BFS took about 84 times as long as reverse DSU. The DSU setup median was 0.874 ms and its total runtime median was 1.047 ms. These values describe the generated workloads on this machine. Both graph size and failure count change across the larger cases.

## Recommendation and Limits

Use BFS for a dashboard where failures and repairs arrive live. Use reverse DSU to replay a known failure-only log, especially when many failures would trigger repeated BFS traversals. For a tiny log with few or zero changes, the measured gain from reverse DSU can disappear. If a file mixes failures and repairs, use BFS. Supporting arbitrary changes with offline DSU would require a different design, such as tracking active intervals and using rollback.

The graph models reachability. Bandwidth, latency, congestion, and physical repair time are outside the model. The benchmark tests synthetic graphs with roughly two links per device, so denser graphs may produce different timings.

A follow-up experiment would hold the topology, graph size, and query schedule fixed while varying failure count from zero to several hundred. Record five runs at each count and compare when DSU's saved traversals first outweigh setup. A separate density sweep could test how that crossover changes as more redundant cables are added.
