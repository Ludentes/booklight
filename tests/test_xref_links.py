"""References in prose become links: «P<n>:<k>» for listed processes, «I:…»/«A:…» for scheme elements; an unknown
scheme key is an error; everything else stays escaped text."""
from bookengine.config import site
from bookengine.xref import link_refs

SCHEMES = {'I': {'F-A2', 'L-A3', 'dead-ends'}, 'A': {'AL3'}}


def run(text, listed=frozenset({1, 3})):
    errors, hrefs = [], []
    html = link_refs(text, set(listed), {1: 34, 3: 43}, SCHEMES, errors, 'P3:2', hrefs)
    return html, errors, hrefs


def test_links_listed_step():
    html, errors, hrefs = run('see P1:6 and P3:43')
    assert f'<a href="{site().base}/processes/1/#p1-6">P1:6</a>' in html
    assert f'<a href="{site().base}/processes/3/#p3-43">P3:43</a>' in html
    assert errors == [] and hrefs == ['/processes/1/#p1-6', '/processes/3/#p3-43']


def test_unlisted_or_missing_step_plain():
    html, errors, _ = run('P9:4, P1:99')
    assert '<a' not in html and html == 'P9:4, P1:99' and errors == []


def test_range_links_its_first_step():
    html, _, _ = run('P1:5–7')
    assert f'<a href="{site().base}/processes/1/#p1-5">P1:5–7</a>' in html


def test_scheme_ref_links():
    html, errors, hrefs = run('path I:L-A3, level A:AL3.')
    assert f'<a href="{site().base}/schemes/identification/#i-l-a3">I:L-A3</a>' in html
    assert f'<a href="{site().base}/schemes/authentication/#a-al3">A:AL3</a>.' in html
    assert errors == [] and '/schemes/identification/#i-l-a3' in hrefs


def test_unknown_scheme_key_errors():
    html, errors, _ = run('I:F-Z9')
    assert errors == ['P3:2: reference «I:F-Z9» — there is no such element in diagram I'] and '<a' not in html


def test_escapes_html():
    html, _, _ = run('<b>P1:6</b> & «I:dead-ends»')
    assert html.startswith('&lt;b&gt;<a ') and '&amp;' in html and '#i-dead-ends">I:dead-ends</a>' in html
