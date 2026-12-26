"""Initialize a private server folder for lower-level rebuild tests."""

from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings


def initialize_server_data(data):
    """Use a throwaway server and discard its source key."""
    init_server(data, ServerSettings("1" * 32, "https://example.com", 8765, None))
