from django.core.management.base import BaseCommand
from django.core.cache import cache
from core.models import PS
from django.db.models import Count


class Command(BaseCommand):
    help = 'Populate cache with texts hierarchy data'

    def handle(self, *args, **options):
        self.stdout.write('Building texts hierarchy...')
        
        def normalize_lang(value):
            if not value:
                return ''
            v = value.strip().lower()
            if v == 'greek' or v in {'grc', 'el', 'ell'} or 'greek' in v:
                return 'Greek'
            if v == 'latin' or v in {'lat', 'la'} or 'latin' in v:
                return 'Latin'
            if v == 'arabic' or v in {'ara', 'ar'} or 'arabic' in v:
                return 'Arabic'
            if v == 'chinese' or v in {'zh', 'zho', 'chi', 'zh-cn', 'zh-hans', 'zh-hant'} or 'chinese' in v:
                return 'Chinese'
            if v == 'persian' or v in {'fa', 'fas', 'per', 'farsi'} or 'persian' in v or 'farsi' in v:
                return 'Persian'
            if v == 'sanskrit' or v in {'sa', 'san'} or 'sanskrit' in v:
                return 'Sanskrit'
            return value.strip().title()

        # Get a small sample for each language
        hierarchy = []
        for lang_name in ['Greek', 'Latin', 'Arabic', 'Chinese', 'Persian', 'Sanskrit']:
            # Find actual data for this language
            if lang_name == 'Greek':
                lang_codes = ['grc', 'el', 'ell', 'greek']
            elif lang_name == 'Latin':
                lang_codes = ['lat', 'la', 'latin']
            elif lang_name == 'Arabic':
                lang_codes = ['ara', 'ar', 'arabic']
            elif lang_name == 'Chinese':
                lang_codes = ['zh', 'zho', 'chi', 'chinese']
            elif lang_name == 'Persian':
                lang_codes = ['fa', 'fas', 'persian', 'farsi']
            elif lang_name == 'Sanskrit':
                lang_codes = ['sa', 'san', 'sanskrit']
            else:
                lang_codes = [lang_name.lower()]
            
            # Get sample authors and titles for this language
            authors_data = {}
            for lang_code in lang_codes:
                triplets = PS.objects.filter(lang__icontains=lang_code).exclude(
                    author__isnull=True
                ).exclude(author='').exclude(
                    title__isnull=True
                ).exclude(title='').values('author', 'title').annotate(
                    count=Count('id')
                )[:50]  # Limit to 50 per language code
                
                for row in triplets:
                    author = row['author']
                    title = row['title']
                    count = row['count']
                    if author not in authors_data:
                        authors_data[author] = {'name': author, 'count': 0, 'titles': []}
                    authors_data[author]['titles'].append({'name': title, 'count': count})
                    authors_data[author]['count'] += count
            
            # Convert to list and sort
            authors_list = list(authors_data.values())
            authors_list.sort(key=lambda x: (x['name'] or '').lower())
            for author in authors_list:
                author['titles'].sort(key=lambda t: (t['name'] or '').lower())
            
            hierarchy.append({
                'name': lang_name,
                'count': sum(a['count'] for a in authors_list),
                'authors': authors_list[:20]  # Limit to 20 authors per language
            })
        
        # Cache the result
        cache.set('texts_hierarchy_v2', hierarchy, 3600)  # Cache for 1 hour
        self.stdout.write(f'Cached hierarchy with {len(hierarchy)} languages')
        for lang in hierarchy:
            self.stdout.write(f'  {lang["name"]}: {len(lang["authors"])} authors, {lang["count"]} total')

