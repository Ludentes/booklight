"""--strict-text promotes only scheme and figure elements without text; a draft step without text stays a warning."""
from bookengine.model import Book, Norm, Process, Scheme, Step
from bookengine.prose import check_prose, check_scheme_prose, strict_text
from bookengine.texts import t


def test_strict_text_promotes_elements_only():
    proc = Process(n=4, title='Draft', actors={}, steps=[Step(process=4, n=1, frm='A', to='B', text='x', basis=['default'])])
    book = Book(processes={4: proc}, norms={'n1': Norm(key='n1', title='Rule 1', meaning='', url='')}, cases=[],
                listed={4}, demo_sha='x', strict=set())
    check_prose(book, {4: {}})
    scheme = Scheme(letter='K', slug='k', title='K', lead='', refs={'a': ['pantry']}, labels={'a': 'Pantry'})
    check_scheme_prose(book, {'K': scheme}, {'K': {}})
    assert set(book.warnings) == {t('prose.msg.no_text', where='P4:1'), t('prose.msg.no_text', where='K:pantry')}
    strict_text(book)
    assert book.errors == [t('prose.msg.no_text', where='K:pantry') + ' (--strict-text)']
