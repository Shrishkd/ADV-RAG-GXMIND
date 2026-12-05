"""Test guard for Python socket connections in a single-process verification run."""
from contextlib import contextmanager
from ipaddress import ip_address
import socket
from unittest.mock import patch


@contextmanager
def loopback_only():
    def guard(original):
        def checked(sock, address):
            if sock.family in (socket.AF_INET,socket.AF_INET6):
                host = address[0]
                if not ip_address(host).is_loopback:
                    raise AssertionError(f"External connection attempted: {host}")
            return original(sock,address)
        return checked
    with patch.object(socket.socket,"connect",guard(socket.socket.connect)), \
         patch.object(socket.socket,"connect_ex",guard(socket.socket.connect_ex)):
        yield
