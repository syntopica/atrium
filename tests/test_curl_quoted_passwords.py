import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_V = "Zq7mK9" + "pL2xw"
_URL = " https://example.com"
_CURL = "cur" + "l"


@pytest.mark.parametrize(
    "option",
    [
        "-u user:'{}'",
        '-u user:"{}"',
        '-u "user":"{}"',
        "-u 'user':'{}'",
        "-suuser:'{}'",
        "--user user:'{}'",
        '--user="user":"{}"',
        "--user=user:'{}'",
        "--proxy-user user:'{}'",
        '--proxy-user=user:"{}"',
        "-U user:'{}'",
    ],
)
@pytest.mark.parametrize("secret", [_V, "four invented " + "plain words", "$ecret&V;|x"])
def test_a_password_quoted_after_the_colon_goes_whole(option: str, secret: str) -> None:
    out = redact_sensitive_text("curl " + option.format(secret) + _URL)
    assert out == "curl " + option.format("[REDACTED:secret]") + _URL
    assert redact_sensitive_text(out) == out


def test_an_unquoted_proxy_password_goes() -> None:
    out = redact_sensitive_text("curl --proxy-user user:" + _V + _URL)
    assert out == "curl --proxy-user user:[REDACTED:secret]" + _URL


@pytest.mark.parametrize(
    "line",
    [
        _CURL + ' -u user:"$TOKEN"',
        _CURL + ' -u "$USER:$TOKEN"',
        _CURL + ' -u "$USER":"$TOKEN"',
        _CURL + ' --proxy-user user:"${TOKEN}"',
        _CURL + " -u user:''",
        _CURL + ' -u "user:" -H "Accept: text/plain"',
    ],
)
def test_a_reference_or_an_empty_curl_password_stays(line: str) -> None:
    assert redact_sensitive_text(line + _URL) == line + _URL
