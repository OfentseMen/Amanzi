"""Publishes synthetic sensor readings over MQTT, standing in for a real gateway.

Topic and payload shape are the contract a real device must match to be a drop-in replacement
(see design/data-model.md):

    topic:   amanzix/<site_id>/<device_id>/reading
    payload: {"device_id": ..., "ts": ISO8601, "metric": "pressure"|"flow", "value": ..., "unit": ...}

Runs a short WNTR hydraulic simulation window every TICK_SECONDS and publishes the latest reading
per device. Leaks are picked up from leak_state.json (written by inject_leak.py) at the start of
every tick, so triggering/clearing a leak takes effect on the next tick without restarting this
process.
"""
import json
import os
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

import leak_state
from network_model import WaterNetworkSimulator

BROKER_HOST = os.environ.get("MQTT_HOST", "localhost")
BROKER_PORT = int(os.environ.get("MQTT_PORT", "1883"))
TICK_SECONDS = float(os.environ.get("TICK_SECONDS", "10"))
SIM_WINDOW_S = int(os.environ.get("SIM_WINDOW_S", "600"))
SIM_TIMESTEP_S = int(os.environ.get("SIM_TIMESTEP_S", "300"))


def _topic(site_id, device_id):
    return f"amanzix/{site_id}/{device_id}/reading"


def _payload(device_id, metric, value, unit):
    return json.dumps({
        "device_id": device_id,
        "ts": datetime.now(timezone.utc).isoformat(),
        "metric": metric,
        "value": round(value, 3),
        "unit": unit,
    })


def _reconcile_leaks(sim):
    desired = leak_state.load()
    for node_id in list(sim.leak_nodes):
        if node_id not in desired:
            sim.clear_leak(node_id)
    for node_id, area in desired.items():
        if sim.leak_nodes.get(node_id) != area:
            sim.set_leak(node_id, area)


def main():
    sim = WaterNetworkSimulator()
    client = mqtt.Client()
    client.connect(BROKER_HOST, BROKER_PORT)
    client.loop_start()

    print(f"Publishing site '{sim.site_id}' to mqtt://{BROKER_HOST}:{BROKER_PORT} "
          f"every {TICK_SECONDS}s ({len(sim.node_ids())} pressure devices + 1 flow device)")

    try:
        while True:
            _reconcile_leaks(sim)
            reading = sim.run_tick(duration_s=SIM_WINDOW_S, timestep_s=SIM_TIMESTEP_S)

            for node_id, pressure_m in reading["pressures"].items():
                client.publish(_topic(sim.site_id, node_id),
                                _payload(node_id, "pressure", pressure_m, "m"))

            client.publish(_topic(sim.site_id, "reservoir"),
                            _payload("reservoir", "flow", reading["reservoir_flow_lps"], "L/s"))

            if sim.leak_nodes:
                print(f"tick: leak(s) active at {list(sim.leak_nodes)}, "
                      f"reservoir flow={reading['reservoir_flow_lps']:.1f} L/s")

            time.sleep(TICK_SECONDS)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
