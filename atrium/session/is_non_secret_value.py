"""Tell a value found after a credential label that is known not to be one."""

from atrium.session.is_code_expression_value import is_code_expression_value
from atrium.session.is_code_reference_value import is_code_reference_value
from atrium.session.is_file_path_value import is_file_path_value
from atrium.session.is_tax_reference_value import is_tax_reference_value
from atrium.session.is_variable_name_value import is_variable_name_value


def is_non_secret_value(value: str, *, quoted: bool, password: bool) -> bool:
    """Whether the value is code, a reference into code, a variable name or a tax reference.

    In quotes the code shapes do not count, since a password may hold any of them; after a
    label that is not a password word, a variable name, a ``[HOME]/`` path and a ``~/`` or
    ``/`` file path still do. Scribe's `isNonSecretValue` applies every shape quoted too.
    """
    if is_tax_reference_value(value):
        return True
    if not quoted:
        return (
            is_code_expression_value(value)
            or is_code_reference_value(value)
            or is_variable_name_value(value)
        )
    return not password and (
        is_variable_name_value(value)
        or value.startswith("[HOME]/")
        # The leading slash would read as an empty first segment.
        or (value.startswith(("~/", "/")) and is_file_path_value(value.removeprefix("/")))
    )
