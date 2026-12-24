import socket

import pytest

from tests.conftest import BlockedNetworkError


@pytest.mark.parametrize("address", [("192.0.2.1", 80), ("example.com", 443)])
def test_socket_guard_blocks_non_loopback(address: tuple[str, int]) -> None:
    with socket.socket() as sock, pytest.raises(BlockedNetworkError):
        sock.connect(address)


def test_socket_guard_blocks_name_resolution() -> None:
    with pytest.raises(BlockedNetworkError):
        socket.create_connection(("example.com", 80))


def test_loopback_is_allowed() -> None:
    with socket.socket() as server, socket.socket() as client:
        server.bind(("127.0.0.1", 0))
        server.listen()
        client.connect(server.getsockname())
