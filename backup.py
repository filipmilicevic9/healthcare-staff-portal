"""Usage: python backup.py path/to/new-backup.db (database only)."""
import argparse
from portal.config import DB
from portal.history import backup_database

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination')
    args = parser.parse_args()
    backup_database(DB, args.destination)
    print('Database backup verified:', args.destination)
