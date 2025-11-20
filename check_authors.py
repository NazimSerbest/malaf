#!/usr/bin/env python
import os
import sys
import django

# Add the current directory to the Python path
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')

# Configure Django
django.setup()

from core.models import PS

authors = ['Homerus Epic.', 'Strabo Geogr.', 'Titus Lucretius Carus', 'Vitruvius']
print('Checking current date fields for target authors:')

for author in authors:
    ps_records = PS.objects.filter(author__icontains=author).values(
        'author', 'date', 'date_earliest_iso', 'date_earliest_num',
        'date_latest_iso', 'date_latest_num'
    )[:5]
    print(f'\n{author}:')
    for r in ps_records:
        print(f'  Author: {r["author"]}, Date: {r["date"]}, Earliest ISO: {r["date_earliest_iso"]}, Earliest Num: {r["date_earliest_num"]}, Latest ISO: {r["date_latest_iso"]}, Latest Num: {r["date_latest_num"]}')
