import fcntl
import hashlib
import os
import sys
import time


HEADER = (b'time\treport\tresult\treport_sha256\tbrief_sha256\tinputs_sha256\tsnapshot\tbase\tspec_dir\t'
          b'conf_sha256\tmodel\tsetup\tenv_sha256\tcmd_sha256\tsettings_sha256\tledger_sha256_before\n')


def append(path, fields):
    if len(fields) != 14 or any(c in field for field in fields for c in '\t\r\n'):
        raise ValueError('invalid review ledger fields')
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'a+b') as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX)
        ledger.seek(0)
        data = ledger.read()
        if data and not (data.startswith(HEADER) and data.endswith(b'\n')):
            raise ValueError('invalid or incomplete review ledger')
        before = hashlib.sha256(data or HEADER).hexdigest()
        stamp = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        row = '\t'.join([stamp, *fields, before]) + '\n'
        ledger.write((b'' if data else HEADER) + row.encode('utf-8'))


if __name__ == '__main__':
    try:
        append(sys.argv[1], sys.argv[2:])
    except (OSError, ValueError) as error:
        sys.exit(f'goldfish: cannot append review ledger: {error}')
