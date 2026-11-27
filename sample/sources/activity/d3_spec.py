# P3 as a process map: cooking the borscht (invented sample).
OUT = 'd3-cooking'
TITLE = 'P3. Cooking the borscht'
SEQ_PREFIX = '3'
ACTORS = {'cook': ('Cook', '#DAE8FC', '#6C8EBF'), 'stove': ('Stove', '#F8CECC', '#B85450'),
          'taster': ('Taster', '#E1D5E7', '#9673A6')}
PHASES = [
    dict(title='A. In the pot', fill='#F8CECC', stroke='#B85450', steps=[
        dict(id='1', text='Brings the broth back to the boil', actor='stove', ref='default', col=0),
        dict(id='2', text='Potatoes, then cabbage', actor='cook', norms=['recipe-card-1'], col=1),
        dict(id='3', text='Fries the zazharka (steps 3–4)', actor='cook', norms=['recipe-card-3'], col=2),
        dict(id='5', text='Rests twenty minutes [later]', actor='stove', ref='default', col=3),
    ]),
    dict(title='B. To the table', fill='#E1D5E7', stroke='#9673A6', steps=[
        dict(id='6', text='Tastes [not implemented]', actor='taster', ref='action', col=0),
        dict(id='7', text='Hands the pot to the hall [project]', actor='cook', norms=['ksc-7'], col=1),
    ]),
]
EDGES = [('1', '2', ''), ('2', '3', ''), ('3', '5', ''), ('5', '6', ''), ('6', '7', '')]
PANEL = ('Exceptions', ['Too salty: the cook adds a peeled potato and simmers ten more minutes'])
