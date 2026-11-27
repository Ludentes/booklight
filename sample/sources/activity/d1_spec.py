# P1 as a process map: buying the vegetables (invented sample).
OUT = 'd1-buying'
TITLE = 'P1. Buying the vegetables'
SEQ_PREFIX = '1'
ACTORS = {'cook': ('Cook', '#DAE8FC', '#6C8EBF'), 'stall': ('Market stall', '#D5E8D4', '#82B366'),
          'pantry': ('Pantry', '#FFF2CC', '#D6B656')}
PHASES = [
    dict(title='A. At the stall', fill='#DAE8FC', stroke='#6C8EBF', steps=[
        dict(id='1', text='Asks for the vegetables of the house borscht', actor='cook', norms=['recipe-card-1'], col=0),
        dict(id='2', text='Weighs them and names the price', actor='stall', ref='product rule', col=1),
        dict(id='Q1', text='Is the beetroot firm?', kind='decision', col=2),
        dict(id='3', text='Refuses soft beetroot', actor='cook', ref='counterparty terms', row=1, col=2),
        dict(id='4', text='Pays', actor='cook', ref='default', col=3),
    ]),
    dict(title='B. Into the pantry', fill='#FFF2CC', stroke='#D6B656', steps=[
        dict(id='5', text='Stores the vegetables in the cold', actor='pantry', norms=['ksc-3'], col=0),
        dict(id='6', text='The vegetables wait for the broth', actor='pantry', ref='action', col=1),
    ]),
]
EDGES = [('1', '2', ''), ('2', 'Q1', ''), ('Q1', '4', 'yes'), ('Q1', '3', 'no'), ('3', '2', ''), ('4', '5', ''),
         ('5', '6', '')]
PANEL = ('Exceptions', ['No firm beetroot at the stall: the cook buys it at the next stall'])
