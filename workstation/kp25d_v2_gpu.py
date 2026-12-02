"""List GPU UUIDs with compute or graphics processes owned by the given Linux UID."""

from pathlib import Path
import sys
from xml.etree import ElementTree


def owned_gpus(snapshot, uid, proc=Path('/proc')):
    devices = {}
    for gpu in snapshot.findall('gpu'):
        uuid = gpu.findtext('uuid')
        processes = gpu.find('processes')
        if not uuid or processes is None:
            raise ValueError('NVIDIA GPU snapshot lacks a UUID or process list')
        devices[uuid] = {int(process.findtext('pid')) for process in processes.findall('process_info')}
    if not devices:
        raise ValueError('NVIDIA GPU snapshot contains no devices')

    busy_pids = set()
    for pid in set().union(*devices.values()):
        try:
            status = (proc / str(pid) / 'status').read_text(encoding='ascii', errors='replace')
        except FileNotFoundError:
            continue  # The process exited after nvidia-smi listed it.
        except PermissionError:
            busy_pids.add(pid)  # Keep the GPU unavailable when its process owner cannot be verified.
            continue
        uids = next(line.split()[1:] for line in status.splitlines() if line.startswith('Uid:'))
        if str(uid) in uids[:2]:
            busy_pids.add(pid)
    return {uuid for uuid, pids in devices.items() if pids & busy_pids}


if __name__ == '__main__':
    for uuid in sorted(owned_gpus(ElementTree.parse(sys.stdin).getroot(), int(sys.argv[1]))):
        print(uuid)
