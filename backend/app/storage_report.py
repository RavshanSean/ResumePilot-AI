"""Private aggregate storage report; requires lifecycle schema."""
import argparse
import json
from app.storage_inventory import snapshot, inventory

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inventory", choices=["local","s3"])
    args = parser.parse_args()
    result = snapshot()
    if args.inventory:
        result["inventory"] = inventory(args.inventory)
    print(json.dumps(result, indent=2))
