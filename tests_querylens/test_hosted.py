import pytest

from querylens.hosted import public_hostname


def test_public_hostname_prefers_render_external_hostname():
    environ = {
        "RENDER_EXTERNAL_HOSTNAME": "querylens.onrender.com",
        "QUERYLENS_PUBLIC_HOST": "querylens.example",
    }
    assert public_hostname(environ) == "querylens.onrender.com"


def test_public_hostname_falls_back_to_public_host():
    assert public_hostname({"QUERYLENS_PUBLIC_HOST": "querylens.example"}) == "querylens.example"
    environ = {"RENDER_EXTERNAL_HOSTNAME": "", "QUERYLENS_PUBLIC_HOST": "querylens.example"}
    assert public_hostname(environ) == "querylens.example"


def test_public_hostname_requires_a_configured_host():
    with pytest.raises(SystemExit, match="public hostname"):
        public_hostname({})
    with pytest.raises(SystemExit, match="public hostname"):
        public_hostname({"RENDER_EXTERNAL_HOSTNAME": "", "QUERYLENS_PUBLIC_HOST": ""})


@pytest.mark.parametrize(
    "hostname",
    [
        "https://querylens.example",
        "querylens.example/path",
        "user@querylens.example",
        "querylens.example ",
        " querylens.example",
        "querylens\texample",
    ],
)
def test_public_hostname_rejects_values_that_cannot_match_a_host_header(hostname):
    with pytest.raises(SystemExit, match="public hostname"):
        public_hostname({"QUERYLENS_PUBLIC_HOST": hostname})
