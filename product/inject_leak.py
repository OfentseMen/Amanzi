"""CLI to trigger or clear a leak in the running simulator.

Usage:
    python inject_leak.py J3 --severity large
    python inject_leak.py J3 --area 0.006
    python inject_leak.py J3 --clear
    python inject_leak.py --reset
"""
import argparse

import leak_state

# Orifice area presets (m^2), tuned against the 11-node network in config/network.yaml:
# "small" is a background leak a customer wouldn't notice; "critical" is a full burst.
SEVERITY_AREAS = {
    "small": 0.0003,
    "medium": 0.0012,
    "large": 0.004,
    "critical": 0.012,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("node_id", nargs="?", help="Node id, e.g. J3")
    parser.add_argument("--severity", choices=SEVERITY_AREAS.keys())
    parser.add_argument("--area", type=float, help="Leak orifice area in m^2, overrides --severity")
    parser.add_argument("--clear", action="store_true", help="Clear the leak at node_id")
    parser.add_argument("--reset", action="store_true", help="Clear every active leak")
    args = parser.parse_args()

    if args.reset:
        leak_state.clear_all()
        print("Cleared all leaks.")
        return

    if not args.node_id:
        parser.error("node_id is required unless --reset is given")

    if args.clear:
        leak_state.clear_leak(args.node_id)
        print(f"Cleared leak at {args.node_id}.")
        return

    area = args.area if args.area is not None else SEVERITY_AREAS.get(args.severity or "large")
    leak_state.set_leak(args.node_id, area)
    print(f"Leak set at {args.node_id}: area={area} m^2 "
          f"({args.severity or 'custom'}). device_publisher.py will pick it up on its next tick.")


if __name__ == "__main__":
    main()
