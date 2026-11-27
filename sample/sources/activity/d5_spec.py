# P5 as a process map: washing up (invented sample; in the sources but not listed in the book).
OUT = 'd5-washing'
TITLE = 'P5. Washing up'
SEQ_PREFIX = '5'
ACTORS = {'cook': ('Cook', '#DAE8FC', '#6C8EBF')}
PHASES = [
    dict(title='A. The sink', fill='#DAE8FC', stroke='#6C8EBF', steps=[
        dict(id='1', text='Washes', actor='cook', ref='default', col=0),
        dict(id='2', text='Dries and hangs up', actor='cook', ref='default', col=1),
    ]),
]
EDGES = [('1', '2', '')]
