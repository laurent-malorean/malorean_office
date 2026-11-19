"""Une adresse web qu'on accepte de lire : http ou https, avec un nom de machine."""

import pytest

from wiki.application.ports import InvalidAddress
from wiki.infrastructure.web_address import http_address


def test_an_http_or_https_address_is_split():
    assert http_address("https://exemple.fr/page?a=1").hostname == "exemple.fr"
    assert http_address("http://exemple.fr:8080/").port == 8080


@pytest.mark.parametrize("url", ["ftp://exemple.fr/", "file:///etc/passwd", "exemple.fr", "https://", "javascript:alert(1)", ""])
def test_any_other_address_is_refused(url):
    with pytest.raises(InvalidAddress, match="seules les adresses http et https"):
        http_address(url)
