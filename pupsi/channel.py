"""Length-framed JSON TCP; counts actual sent bytes, including framing.

Loopback research transport only. Remote deployment requires authenticated
confidential channels; do not expose these listeners to untrusted networks.
"""
import base64
import json
import socket
import struct
import time


def binary(obj):
    if isinstance(obj, bytes):
        return {'$b64': base64.b64encode(obj).decode('ascii')}
    raise TypeError(type(obj).__name__)


def unbinary(obj):
    if set(obj) == {'$b64'}:
        return base64.b64decode(obj['$b64'], validate=True)
    if set(obj) == {'$uint'}:
        return int.from_bytes(base64.b64decode(obj['$uint'], validate=True), 'big')
    if set(obj) == {'$bytes'}:
        return bytes.fromhex(obj['$bytes'])
    return obj


def encode_wire(obj):
    # Large public keys / ciphertexts avoid slow decimal conversion and its
    # ~2.4x size overhead over raw bytes. Protocol objects decode identically.
    if isinstance(obj, int) and obj.bit_length() > 256 and obj >= 0:
        raw = obj.to_bytes((obj.bit_length() + 7) // 8, 'big')
        return {'$uint': base64.b64encode(raw).decode('ascii')}
    if isinstance(obj, (list, tuple)):
        return [encode_wire(v) for v in obj]
    if isinstance(obj, dict):
        return {key: encode_wire(value) for key, value in obj.items()}
    return obj


class Channel:
    def __init__(self, sock):
        self.sock = sock
        sock.settimeout(600)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sent = 0
        self.received = 0

    def send(self, obj):
        self.send_prepared(self.prepare_frame(obj))

    @staticmethod
    def prepare_frame(obj):
        data = json.dumps(encode_wire(obj), default=binary, separators=(',', ':')).encode()
        return struct.pack('!Q', len(data)) + data

    def send_prepared(self, frame):
        if not isinstance(frame, bytes) or len(frame) < 8 or struct.unpack('!Q', frame[:8])[0] != len(frame)-8:
            raise ValueError('invalid prepared wire frame')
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
