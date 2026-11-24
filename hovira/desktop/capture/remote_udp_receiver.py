"""
HOVIRA High-Speed Remote Telemetry Receiver (Mode B Host)
Receives 60 FPS binary landmark packets from Android phone over local Wi-Fi (UDP)
and USB Direct (TCP via adb reverse).
Features latest-frame-only non-blocking delivery and zero buffer accumulation.
"""
import socket
import threading
import time
from typing import Optional, Callable
from hovira.core.protocols.packet_schema import HoviraPacket, PacketSerializer
from hovira.core.protocols.binary_protocol import BinaryProtocolHandler, ProtocolState
from hovira.core.protocols.crypto import CryptoEngine


class RemoteUdpReceiver:
    """Dual UDP and TCP receiver thread capturing Android hand telemetry."""

    DEFAULT_PORT = 54321
    BUFFER_SIZE = 1024

    def __init__(self, port: int = DEFAULT_PORT, crypto: Optional[CryptoEngine] = None):
        self.port = port
        self.crypto = crypto or CryptoEngine()
        self.handler = BinaryProtocolHandler(self.crypto)
        self._socket: Optional[socket.socket] = None
        self._tcp_socket: Optional[socket.socket] = None
        self._udp_thread: Optional[threading.Thread] = None
        self._tcp_thread: Optional[threading.Thread] = None
        self._running = False
        self._latest_packet: Optional[HoviraPacket] = None
        self._lock = threading.Lock()

        # Connect handler callbacks
        self.handler.on_packet = self._on_packet_internal

    def _on_packet_internal(self, packet: HoviraPacket) -> None:
        with self._lock:
            self._latest_packet = packet

    def start(self, host: str = "0.0.0.0") -> bool:
        """Starts background UDP and TCP listener threads."""
        if self._running:
            return True

        # 1. Bind UDP socket
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024 * 1024)
            except Exception:
                pass
            self._socket.bind((host, self.port))
            self._socket.settimeout(0.2)
        except Exception as e:
            print(f"[RemoteReceiver] UDP bind notice: {e}")
            if self._socket:
                self._socket.close()
                self._socket = None

        # 2. Bind TCP socket (for USB adb reverse & direct TCP stream)
        try:
            self._tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._tcp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._tcp_socket.bind((host, self.port))
            self._tcp_socket.listen(2)
            self._tcp_socket.settimeout(0.5)
        except Exception as e:
            print(f"[RemoteReceiver] TCP bind notice: {e}")
            if self._tcp_socket:
                self._tcp_socket.close()
                self._tcp_socket = None

        if not self._socket and not self._tcp_socket:
            return False

        self._running = True
        if self._socket:
            self._udp_thread = threading.Thread(target=self._listen_udp_loop, daemon=True)
            self._udp_thread.start()
        if self._tcp_socket:
            self._tcp_thread = threading.Thread(target=self._listen_tcp_loop, daemon=True)
            self._tcp_thread.start()

        print(f"[RemoteReceiver] Server listening on {host}:{self.port} (UDP + TCP)")
        return True

    def stop(self) -> None:
        """Stops listeners and closes sockets."""
        self._running = False
        if self._udp_thread and self._udp_thread.is_alive():
            self._udp_thread.join(timeout=1.0)
        if self._tcp_thread and self._tcp_thread.is_alive():
            self._tcp_thread.join(timeout=1.0)

        for sock in [self._socket, self._tcp_socket]:
            if sock:
                try:
                    sock.close()
                except Exception:
                    pass
        self._socket = None
        self._tcp_socket = None

    def get_latest_packet(self) -> Optional[HoviraPacket]:
        """Returns the most recent physical packet, consuming it to prevent duplicate dispatch."""
        with self._lock:
            pkt = self._latest_packet
            self._latest_packet = None
            return pkt

    def _listen_udp_loop(self) -> None:
        while self._running:
            if not self._socket:
                break
            try:
                data, addr = self._socket.recvfrom(self.BUFFER_SIZE)
                self.handler.process_raw_bytes(data)
            except socket.timeout:
                self.handler.check_heartbeat()
            except Exception:
                if self._running:
                    time.sleep(0.01)

    def _listen_tcp_loop(self) -> None:
        while self._running:
            if not self._tcp_socket:
                break
            try:
                client_sock, addr = self._tcp_socket.accept()
                client_sock.settimeout(5.0)  # Check running flag periodically, don't drop on idle hand
                client_thread = threading.Thread(
                    target=self._handle_tcp_client, args=(client_sock, addr), daemon=True
                )
                client_thread.start()
            except socket.timeout:
                pass
            except Exception:
                if self._running:
                    time.sleep(0.05)

    def _handle_tcp_client(self, client_sock: socket.socket, addr) -> None:
        buf = bytearray()
        PACKET_SIZE = 166
        MAGIC = b"HOVR"
        try:
            while self._running:
                try:
                    chunk = client_sock.recv(4096)
                except socket.timeout:
                    continue  # Keep socket alive during hand-off / idle pause
                if not chunk:
                    break
                buf.extend(chunk)

                # Self-healing stream alignment: synchronizes strictly on b"HOVR" magic header
                while len(buf) >= PACKET_SIZE:
                    magic_idx = buf.find(MAGIC)
                    if magic_idx == -1:
                        # Magic not found anywhere; keep last 3 bytes in case magic is split across chunks
                        buf = buf[-3:]
                        break
                    if magic_idx > 0:
                        # Discard out-of-sync bytes preceding magic
                        del buf[:magic_idx]
                        if len(buf) < PACKET_SIZE:
                            break

                    # buf now starts with b"HOVR" and has at least PACKET_SIZE bytes
                    packet_bytes = bytes(buf[:PACKET_SIZE])
                    del buf[:PACKET_SIZE]
                    self.handler.process_raw_bytes(packet_bytes)
        except Exception:
            pass
        finally:
            try:
                client_sock.close()
            except Exception:
                pass
