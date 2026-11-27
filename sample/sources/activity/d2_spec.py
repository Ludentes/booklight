# P2 as a process map: making the broth (invented sample). Box 2 stands for scheme K's page.
OUT = 'd2-broth'
TITLE = 'P2. Making the broth'
SEQ_PREFIX = '2'
ACTORS = {'cook': ('Cook', '#DAE8FC', '#6C8EBF'), 'stove': ('Stove', '#F8CECC', '#B85450'),
          'pantry': ('Pantry', '#FFF2CC', '#D6B656')}
NORMS = {'recipe-card-4': ('House Recipe Book, card 4', 'the broth simmers for two hours',
                           'https://example.com/house-recipe-book#card-4')}
PHASES = [
    dict(title='A. The broth', fill='#F8CECC', stroke='#B85450', steps=[
        dict(id='1', text='Takes the meat and the vegetables', actor='cook', norms=['recipe-card-1'], col=0),
        dict(id='2', text='Brings the meat to the boil on the big stove (scheme K)', actor='stove', norms=['ksc-5'],
             link='/book/schemes/kitchen-layout/', col=1),
        dict(id='3', text='Skims the foam', actor='cook', ref='default', col=2),
        dict(id='4', text='Simmers for two hours', actor='stove', norms=['recipe-card-4'], col=3),
        dict(id='5', text='Strains the broth', actor='cook', ref='action', col=4),
    ]),
]
EDGES = [('1', '2', ''), ('2', '3', ''), ('3', '4', ''), ('4', '5', '')]
PANEL = ('Exceptions', ['The broth boiled hard: it turns cloudy; the cook strains it through a cloth'])
