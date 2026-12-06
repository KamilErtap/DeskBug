"""Offline restore CLI. Close DeskBug first; restoration requires an explicit flag."""
import argparse
from pet_manager import PetManager
from persistence import data_directory
from save_operations import SaveOperations, validate_backup

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['restore'])
    parser.add_argument('backup')
    parser.add_argument('--data-dir',default=str(data_directory()))
    parser.add_argument('--confirm-restore',action='store_true')
    args=parser.parse_args()
    if not args.confirm_restore:parser.error('Use --confirm-restore after closing DeskBug.')
    try:
        validate_backup(args.backup)
        manager=PetManager(args.data_dir)
        backup=SaveOperations(manager).restore(args.backup,confirmed=True)
    except (OSError,ValueError,RuntimeError) as error:
        parser.exit(1,'Restore failed: '+str(error)+'\n')
    print('Progress restored. Previous state backed up at:',backup)
