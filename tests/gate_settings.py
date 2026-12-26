"""Settings of the in-process memory server the gate tests call."""

from atrium.server.server_settings import ServerSettings

SETTINGS = ServerSettings(
    server_id="0" * 32,
    url="https://memory.example.com",
    port=8765,
    socket=None,
    words_only=True,
)
