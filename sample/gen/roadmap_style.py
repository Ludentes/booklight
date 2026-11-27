"""The borscht roadmap's look: lane colours and labels, the people Gantt's order, the outside arrow and the flags."""
import datetime as dt

from bookengine.config import RoadmapStyle

FLAGS = ('⚠', 'by client', 'blocked', 'critical', 'additional', 'design')
STYLE = RoadmapStyle(lane_colors={'KIT': '#c0392b', 'SUP': '#2e8b57', 'HALL': '#2f6db5'},
                     lane_labels={'KIT': 'Kitchen', 'SUP': 'Supply', 'HALL': 'Dining room'},
                     people_order=('COOK-1', 'COOK-2', 'BUYER'), outside_arrow='Inspection ≈3 weeks →', flags=FLAGS,
                     # the kitchen's own vocabulary; the words are in sample/prose/texts.json
                     codes={'role': {'COOK': 'kitchen.role_cook', 'BUYER': 'kitchen.role_buyer', 'HALL': 'kitchen.role_hall'},
                            'risk_source': {'WEATHER': 'kitchen.risk_weather', 'TASTE': 'kitchen.risk_taste',
                                            'SUPPLY': 'kitchen.risk_supply'},
                            'owner': {'us': 'kitchen.owner_us'},
                            'flag': {'⚠': 'kitchen.flag_inspector', 'additional': 'kitchen.flag_additional',
                                     'design': 'kitchen.flag_design'}})
AXIS_START = dt.date(2027, 3, 1)      # a Monday
AXIS_MIN_END = dt.date(2027, 5, 3)
RESERVE_LANE = 'KIT'
