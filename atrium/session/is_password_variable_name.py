"""Identify password variables, including client-specific names."""

import re


def is_password_variable_name(name: str) -> bool:
    """Include PGPASSWORD and MYSQL_PWD, preserving PWD, OLDPWD and OLD_PWD."""
    return (
        name != "OLD_PWD"
        and re.fullmatch(r"[A-Z][A-Z0-9_]*(?:PASSWORD|PASSWD|_PWD)|PASSWORD|PASSWD", name)
        is not None
    )
