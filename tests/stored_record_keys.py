"""The job keys of the records a server folder holds."""


def stored_record_keys(data):
    return sorted(path.stem for path in (data / "synthesis" / "records").glob("*.json"))
