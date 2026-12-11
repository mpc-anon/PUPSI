"""Length-framed JSON TCP; counts actual sent bytes, including framing.

Loopback research transport only. Remote deployment requires authenticated
confidential channels; do not expose these listeners to untrusted networks.
"""
import json
import socket
import struct
import time


def binary(obj):
    if isinstance(obj, bytes):
        return {'$bytes': obj.hex()}
    raise TypeError(type(obj).__name__)


def unbinary(obj):
    if set(obj) == {'$bytes'}:
        return bytes.fromhex(obj['$bytes'])
    return obj


class Channel:
    def __init__(self, sock):
        self.sock = sock
        sock.settimeout(600)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sent = 0
        self.received = 0

    def send(self, obj):
        data = json.dumps(obj, default=binary, separators=(',', ':')).encode()
        frame = struct.pack('!Q', len(data)) + data
        self.sock.sendall(frame)
        self.sent += len(frame)

    def _read(self, n):
        parts = bytearray()
        while len(parts) < n:
            block = self.sock.recv(n - len(parts))
            if not block:
                raise EOFError('peer closed before completing protocol')
            parts.extend(block)
        return bytes(parts)

    def recv(self):
        size = struct.unpack('!Q', self._read(8))[0]
        if size > 512 * 1024 * 1024:
            raise ValueError('frame exceeds reference implementation limit')
        data = self._read(size)
        self.received += size + 8
        return json.loads(data, object_hook=unbinary)

    def barrier(self, role):
        if role == 'S':
            self.send('barrier')
            if self.recv() != 'barrier':
                raise ValueError('barrier mismatch')
        else:
            if self.recv() != 'barrier':
                raise ValueError('barrier mismatch')
            self.send('barrier')


def listener(port):
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(('127.0.0.1', port))
    sock.listen(4)
    return sock


def connect(port):
    for _ in range(300):
        try:
            return Channel(socket.create_connection(('127.0.0.1', port), timeout=2))
        except (ConnectionRefusedError, TimeoutError):
            time.sleep(0.1)
    raise TimeoutError(f'no listener on {port}')
