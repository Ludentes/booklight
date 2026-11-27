# P4 as a process map: serving (invented sample; published as a draft).
OUT = 'd4-serving'
TITLE = 'P4. Serving'
SEQ_PREFIX = '4'
ACTORS = {'cook': ('Cook', '#DAE8FC', '#6C8EBF'), 'guest': ('Guest', '#D5E8D4', '#82B366')}
PHASES = [
    dict(title='A. At the table', fill='#D5E8D4', stroke='#82B366', steps=[
        dict(id='1', text='Ladles into warm bowls', actor='cook', norms=['ksc-7'], col=0),
        dict(id='2', text='Smetana and dill', actor='cook', ref='product rule', col=1),
        dict(id='3', text='Pampushky on request', actor='guest', ref='counterparty terms', col=2),
    ]),
]
EDGES = [('1', '2', ''), ('2', '3', '')]
