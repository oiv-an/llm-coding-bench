import copy
import json
import os
import shutil
import struct


def _validate_value(v):
    if v is None or isinstance(v, (bool, int, str, float)):
        return
    if isinstance(v, list):
        for x in v:
            _validate_value(x)
        return
    if isinstance(v, dict):
        for k, x in v.items():
            if not isinstance(k, str):
                raise TypeError('dict keys must be str')
            _validate_value(x)
        return
    raise TypeError('unsupported value type')


class KVStore:
    def __init__(self, directory: str):
        os.makedirs(directory, exist_ok=True)
        self._dir = directory
        self._path = os.path.join(directory, 'data.wal')
        self._closed = False
        self._data = {}
        self._tx = []
        self._load()

    def _load(self):
        tmp = self._path + '.tmp'
        if os.path.exists(tmp) and not os.path.exists(self._path):
            os.replace(tmp, self._path)
        if not os.path.exists(self._path):
            return
        data = {}
        with open(self._path, 'rb') as f:
            while True:
                hdr = f.read(4)
                if len(hdr) < 4:
                    break
                (n,) = struct.unpack('>I', hdr)
                payload = f.read(n)
                crc_b = f.read(4)
                if len(payload) < n or len(crc_b) < 4:
                    break
                (crc,) = struct.unpack('>I', crc_b)
                import zlib
                if zlib.crc32(payload) & 0xffffffff != crc:
                    break
                try:
                    rec = json.loads(payload.decode('utf-8'))
                except Exception:
                    break
                if not isinstance(rec, list):
                    break
                for op in rec:
                    if op[0] == 's':
                        data[op[1]] = op[2]
                    elif op[0] == 'd':
                        data.pop(op[1], None)
                    elif op[0] == 'c':
                        data = {}
        self._data = data

    def _check(self):
        if self._closed:
            raise RuntimeError('closed')

    def _append(self, ops):
        payload = json.dumps(ops, ensure_ascii=False).encode('utf-8')
        import zlib
        crc = zlib.crc32(payload) & 0xffffffff
        with open(self._path, 'ab') as f:
            f.write(struct.pack('>I', len(payload)))
            f.write(payload)
            f.write(struct.pack('>I', crc))
            f.flush()
            os.fsync(f.fileno())

    def _visible(self):
        d = copy.deepcopy(self._data)
        for tx in self._tx:
            for op in tx:
                if op[0] == 's':
                    d[op[1]] = copy.deepcopy(op[2])
                elif op[0] == 'd':
                    d.pop(op[1], None)
        return d

    def get(self, key: str, default=None):
        self._check()
        return copy.deepcopy(self._visible().get(key, default))

    def set(self, key: str, value) -> None:
        self._check()
        if not isinstance(key, str) or not key:
            raise ValueError('bad key')
        _validate_value(value)
        if self._tx:
            self._tx[-1].append(['s', key, copy.deepcopy(value)])
        else:
            self._append([['s', key, value]])
            self._data[key] = copy.deepcopy(value)

    def delete(self, key: str) -> bool:
        self._check()
        if not isinstance(key, str) or not key:
            raise ValueError('bad key')
        vis = self._visible()
        if key not in vis:
            return False
        if self._tx:
            self._tx[-1].append(['d', key])
        else:
            self._append([['d', key]])
            self._data.pop(key, None)
        return True

    def keys(self, prefix: str = "") -> list[str]:
        self._check()
        return sorted(k for k in self._visible() if k.startswith(prefix))

    def begin(self) -> None:
        self._check()
        self._tx.append([])

    def commit(self) -> None:
        self._check()
        if not self._tx:
            raise RuntimeError('no transaction')
        ops = self._tx.pop()
        if not self._tx:
            if ops:
                self._append(ops)
                for op in ops:
                    if op[0] == 's':
                        self._data[op[1]] = copy.deepcopy(op[2])
                    elif op[0] == 'd':
                        self._data.pop(op[1], None)
        else:
            self._tx[-1].extend(ops)

    def rollback(self) -> None:
        self._check()
        if not self._tx:
            raise RuntimeError('no transaction')
        self._tx.pop()

    def compact(self) -> None:
        self._check()
        if self._tx:
            raise RuntimeError('transaction open')
        tmp = self._path + '.tmp'
        ops = [['c']] + [['s', k, v] for k, v in self._data.items()]
        payload = json.dumps(ops, ensure_ascii=False).encode('utf-8')
        import zlib
        crc = zlib.crc32(payload) & 0xffffffff
        with open(tmp, 'wb') as f:
            f.write(struct.pack('>I', len(payload)))
            f.write(payload)
            f.write(struct.pack('>I', crc))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self._path)

    def close(self) -> None:
        if self._closed:
            return
        self._tx.clear()
        self._closed = True
