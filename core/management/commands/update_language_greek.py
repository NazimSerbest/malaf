from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import PS


class Command(BaseCommand):
    help = 'Update language from Latin to Greek for PS records where author contains dot, language is Latin, and content_text contains α, excluding specific authors'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes',
        )

    def handle(self, *args, **options):
        # List of excluded authors
        excluded_authors = [
            "Aquilius, comoed.",
            "Marcus Iunius Brutus [iur.]",
            "Marcus Porcius Cato M.f.M.n.",
            "Q. Fabius Maximus Servilianus",
            "M. Aemilius Lepidus Porcina",
            "Q. Caecilius Metellus Maced.",
            "Papinius, epigram.",
            "L. Aemilius L.f.M.n. Paulus",
            "P. Cornel. Scipio Afr. ma.",
            "P. Cornel. Scipio Aem. Afr.",
            "P. Cornel. Scipio Nasica Ser.",
            "L. Aelius Praeconinus Stilo",
            "Marcus Iunius Brutus [tyr.]",
            "Q. Lutatius Catulus iunior",
            "Commentarius Anquisit. Sergii",
            "Iuventius, comoed.",
            "Cn. Cornel. Lentulus Marcell.",
            "Manilius, poet.",
            "Gaius Memmius L. f.",
            "M. Valerius Messalla Rufus",
            "Q. Caecilius Metellus Numid.",
            "Novius, comoed.",
            "Q. Pompeius Q.f.A.n. Rufus",
            "Q. Pompeius Q.f.Q.n. Rufus",
            "Q. Mucius Scaevola [pontifex]",
            "Valerius, comoed.",
            "P. Terentius Varro Atacinus",
            "Cn. Arulenus Caelius Sabinus",
            "L. Iunius Moderatus Columella",
            "Cn. Cornel. Lentulus Gaetulicus",
            "Gracchus, trag.",
            "M. Valerius Messalla Corvinus",
            "C. Iul. Caes. Augustus Octavianus",
            "Balbus, grom.",
            "Didascaliae et Argum. in Plautum",
            "Didascaliae et Per. in Terentium",
            "Gaius, iur. Gaius",
            "Hyginus, myth.",
            "C. Plinius Caecilius Secundus Pliny",
            "Imp. Marcus Ulpius Traianus Trajan",
            "Altercatio Hadr. et Epicteti",
            "Albinus, poet.",
            "Q. Aurelius Memmius Symmachus",
            "L. Aurel. Avianius Symmachus",
            "Argum. Aen. et Tetrast.",
            "Titius, gram."
        ]

        # Find records that match the criteria
        queryset = PS.objects.filter(
            author__contains='.',  # Author contains a dot
            lang='Latin',  # Language is Latin
            content_text__contains='α'  # Content text contains α
        ).exclude(
            author__in=excluded_authors  # Exclude the specified authors
        )

        total_matches = queryset.count()
        
        if options['dry_run']:
            self.stdout.write(
                self.style.WARNING(f'DRY RUN: Would update {total_matches} records')
            )
            
            # Show first 10 matches as examples
            for ps in queryset[:10]:
                self.stdout.write(f'  - ID: {ps.id}, Author: {ps.author}, Title: {ps.title}')
            
            if total_matches > 10:
                self.stdout.write(f'  ... and {total_matches - 10} more records')
                
        else:
            if total_matches == 0:
                self.stdout.write(
                    self.style.SUCCESS('No records found matching the criteria')
                )
                return

            # Perform the update
            with transaction.atomic():
                updated_count = queryset.update(lang='Greek')
                
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Successfully updated {updated_count} records from Latin to Greek'
                    )
                )

        # Show summary statistics
        self.stdout.write('\nSummary:')
        self.stdout.write(f'Total records matching criteria: {total_matches}')
        self.stdout.write(f'Excluded authors: {len(excluded_authors)}')
        
        # Show some statistics about the excluded authors
        excluded_count = PS.objects.filter(
            author__contains='.',
            lang='Latin',
            content_text__contains='α',
            author__in=excluded_authors
        ).count()
        
        self.stdout.write(f'Records excluded due to author list: {excluded_count}')
