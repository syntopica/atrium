"""Tell ``bin/atrium-refresh`` where the configured archive and state live."""

from atrium.state.archive_path import archive_path
from atrium.state.state_directory import state_directory


def print_refresh_paths() -> None:
    """Print the archive file, then the state directory, one per line."""
    print(archive_path())
    print(state_directory())


if __name__ == "__main__":
    print_refresh_paths()
