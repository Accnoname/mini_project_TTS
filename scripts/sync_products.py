import argparse
import logging
from services.sync import SyncBusy, run_sync


def main():
    parser = argparse.ArgumentParser(description="Full MySQL to MongoDB product sync")
    parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        result = run_sync()
        print({k: v for k, v in result.items() if k != "_id"})
    except SyncBusy as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
