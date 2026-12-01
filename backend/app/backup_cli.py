"""Use the running container's configuration and shared maintenance lease."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile

from .services.backup import create_backup, get_backups_dir, restore_backup


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['backup', 'restore'])
    parser.add_argument('filename', nargs='?')
    parser.add_argument('--stdin', action='store_true')
    args = parser.parse_args()
    if args.action == 'backup':
        result = create_backup(True)
        print('Unchanged; existing backup retained.' if result == 'skipped' else get_backups_dir() / result)
    elif args.stdin:
        # Accept legacy host archives without interpreting paths inside the tar.
        with tempfile.NamedTemporaryFile(dir=get_backups_dir(), suffix='.tar.gz') as stream:
            shutil.copyfileobj(sys.stdin.buffer, stream)
            stream.flush()
            restore_backup(Path(stream.name).name)
        print('Restore completed.')
    else:
        if not args.filename:
            parser.error('restore requires a stored backup filename or --stdin')
        restore_backup(args.filename)
        print('Restore completed.')


if __name__ == '__main__':
    main()
