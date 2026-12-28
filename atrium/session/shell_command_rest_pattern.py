"""The rest of a shell command after its name, for rules that look only inside one."""

# It ends at a newline that no backslash continues, a pipe, ``;`` or ``&&`` outside quotes,
# and it never fails, so a pattern that ends in it does not backtrack. A string between
# escaped quotes is taken whole, so a ``;`` inside it ends nothing. Both runs are bounded:
# a string of more than 1,024 characters between escaped quotes is read piece by piece.
SHELL_COMMAND_REST_PATTERN = (
    r"(?:(?P<escaped>\\{1,64}[\"'])(?:(?!(?P=escaped)|\\[rn])[^\n]){0,1024}(?P=escaped)|"
    r"\\\\\\[rn]|\\\r?\n|\\[^rn\r\n]|\"(?:\\[^\n]|[^\"\\\n])*\"|'[^'\n]*'|&(?!&)|[^\\\n|;&\"']|[\"'])*"
)
