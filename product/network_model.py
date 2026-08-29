"""WNTR-backed hydraulic model of the pilot network.

Ported from MVPs/mvp-2/epanet_simulator.py, but:
  - topology is loaded from config/network.yaml (the same 11-node network as the public
    demo in Website/revamp/demo/network-data.js) instead of a hardcoded 6-node toy network.
  - runs repeatable short ticks instead of one long batch simulation, so it can be driven
    in a continuous loop by device_publisher.py.
  - leaks use WNTR's actual pressure-driven leak model (Junction.add_leak), not a fixed
    demand offset, so pressure propagates through the network the way a real burst would.
"""
import math
from pathlib import Path

import wntr
import yaml

CONFIG_PATH = Path(__file__).parent / "config" / "network.yaml"

_METERS_PER_DEGREE_LAT = 111_320.0


def _meters_between(lat1, lon1, lat2, lon2):
    lon_m = _METERS_PER_DEGREE_LAT * math.cos(math.radians((lat1 + lat2) / 2))
    dy = (lat2 - lat1) * _METERS_PER_DEGREE_LAT
    dx = (lon2 - lon1) * lon_m
    return math.hypot(dx, dy)


def _to_xy(lat, lon, origin_lat, origin_lon):
    lon_m = _METERS_PER_DEGREE_LAT * math.cos(math.radians(origin_lat))
    return ((lon - origin_lon) * lon_m, (lat - origin_lat) * _METERS_PER_DEGREE_LAT)


class WaterNetworkSimulator:
    def __init__(self, config_path=CONFIG_PATH):
        with open(config_path) as f:
            self.config = yaml.safe_load(f)
        self.site_id = self.config["site_id"]
        self.leak_nodes = {}  # node_id -> area_m2
        self.wn = None
        self._build_network()

    def _build_network(self):
        cfg = self.config
        wn = wntr.network.WaterNetworkModel()
        wn.options.hydraulic.demand_model = "PDD"
        wn.options.hydraulic.minimum_pressure = 0
        wn.options.hydraulic.required_pressure = 15

        reservoir = cfg["reservoir"]
        origin_lat, origin_lon = reservoir["lat"], reservoir["lon"]
        wn.add_reservoir(
            reservoir["id"],
            base_head=reservoir["base_head_m"],
            coordinates=_to_xy(reservoir["lat"], reservoir["lon"], origin_lat, origin_lon),
        )

        coords = {reservoir["id"]: (reservoir["lat"], reservoir["lon"])}
        for node_id, node in cfg["nodes"].items():
            wn.add_junction(
                node_id,
                base_demand=node["demand_lps"] / 1000.0,  # L/s -> m3/s
                elevation=node["elevation"],
                coordinates=_to_xy(node["lat"], node["lon"], origin_lat, origin_lon),
            )
            coords[node_id] = (node["lat"], node["lon"])

        for pipe in cfg["pipes"]:
            length = max(50.0, _meters_between(*coords[pipe["from"]], *coords[pipe["to"]]))
            wn.add_pipe(
                pipe["id"],
                pipe["from"],
                pipe["to"],
                length=length,
                diameter=pipe["diameter"],
                roughness=120,
            )

        self.wn = wn

    def node_ids(self):
        return list(self.config["nodes"].keys())

    def set_leak(self, node_id, area_m2):
        """Add (or resize) a leak at a node. area_m2 is the effective orifice area."""
        if node_id not in self.config["nodes"]:
            raise ValueError(f"unknown node {node_id}")
        node = self.wn.get_node(node_id)
        if node_id in self.leak_nodes:
            node.remove_leak(self.wn)
        node.add_leak(self.wn, area=area_m2, discharge_coeff=0.75, start_time=0)
        self.leak_nodes[node_id] = area_m2

    def clear_leak(self, node_id):
        if node_id in self.leak_nodes:
            self.wn.get_node(node_id).remove_leak(self.wn)
            del self.leak_nodes[node_id]

    def clear_all_leaks(self):
        for node_id in list(self.leak_nodes):
            self.clear_leak(node_id)

    def run_tick(self, duration_s=600, timestep_s=300):
        """Run a short simulation window and return the latest readings.

        WNTR controls (including leak start/end) latch their "already fired" state on the
        model, so a control added after a previous run_sim() call won't retrigger unless the
        model's state is reset first — hence reset_initial_values() on every tick.
        """
        self.wn.options.time.duration = duration_s
        self.wn.options.time.hydraulic_timestep = timestep_s
        self.wn.options.time.report_timestep = timestep_s
        self.wn.reset_initial_values()

        sim = wntr.sim.WNTRSimulator(self.wn)
        results = sim.run_sim()

        last_t = results.node["pressure"].index[-1]
        pressures = results.node["pressure"].loc[last_t]

        reservoir_out_m3s = 0.0
        for pipe in self.config["pipes"]:
            if pipe["from"] == self.config["reservoir"]["id"]:
                reservoir_out_m3s += abs(results.link["flowrate"].loc[last_t, pipe["id"]])

        return {
            "pressures": {n: float(pressures[n]) for n in self.node_ids()},
            "reservoir_flow_lps": reservoir_out_m3s * 1000.0,
        }


if __name__ == "__main__":
    sim = WaterNetworkSimulator()
    print(f"Built network with {len(sim.node_ids())} nodes for site '{sim.site_id}'")
    baseline = sim.run_tick()
    print("Baseline pressures (m):", {k: round(v, 1) for k, v in baseline["pressures"].items()})
    print("Reservoir flow (L/s):", round(baseline["reservoir_flow_lps"], 2))

    sim.set_leak("J3", area_m2=0.01)
    leak = sim.run_tick()
    print("\nAfter injecting a leak at J3:")
    print("Pressures (m):", {k: round(v, 1) for k, v in leak["pressures"].items()})
    print("Reservoir flow (L/s):", round(leak["reservoir_flow_lps"], 2))
