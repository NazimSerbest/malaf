from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Recreate SQLite FTS5 table ps_fts with prefix indexes and backfill from core_ps.content_text."

    def add_arguments(self, parser):
        parser.add_argument('--prefix', type=str, default='3 4 5 6', help="Space-separated prefix lengths, e.g. '3 4 5 6'")
        parser.add_argument('--remove-diacritics', type=int, default=2, choices=[0, 1, 2], help='unicode61 remove_diacritics option (0/1/2)')
        parser.add_argument('--no-swap', action='store_true', help='Create ps_fts_new and backfill without swapping to ps_fts')

    def handle(self, *args, **options):
        if connection.vendor != 'sqlite':
            self.stdout.write(self.style.WARNING('This command only supports SQLite backends.'))
            return

        prefix = options['prefix']
        remove_diacritics = options['remove_diacritics']
        no_swap = options['no_swap']

        # Some SQLite builds expect tokenize options without '=' (e.g., "remove_diacritics 2").
        # Use self-contained FTS (no external content) for robust backfill
        create_sql = f"""
        CREATE VIRTUAL TABLE ps_fts_new USING fts5(
          content_text,
          tokenize='unicode61 remove_diacritics {remove_diacritics}',
          prefix='{prefix}'
        )
        """

        # Backfill directly (rowid maps to PS.id)
        backfill_sql = (
            "INSERT INTO ps_fts_new(rowid, content_text)\n"
            "SELECT id, content_text FROM core_ps"
        )

        # Triggers: we keep it simple per user requirements (insert-only)
        insert_trigger_sql = """
        CREATE TRIGGER IF NOT EXISTS core_ps_ai AFTER INSERT ON core_ps BEGIN
          INSERT INTO ps_fts(rowid, content_text) VALUES(new.id, new.content_text);
        END;
        """

        with connection.cursor() as cursor:
            # Drop any previous staging table
            try:
                cursor.execute("DROP TABLE IF EXISTS ps_fts_new")
            except Exception:
                pass

            self.stdout.write('Creating ps_fts_new...')
            cursor.execute(create_sql)

            self.stdout.write('Backfilling ps_fts_new from core_ps... (this may take a while)')
            cursor.execute(backfill_sql)

            if not no_swap:
                self.stdout.write('Swapping ps_fts_new -> ps_fts...')
                # Drop trigger if exists to avoid referencing old table during swap
                try:
                    cursor.execute("DROP TRIGGER IF EXISTS core_ps_ai")
                except Exception:
                    pass
                # Drop old ps_fts if exists, then rename
                cursor.execute("DROP TABLE IF EXISTS ps_fts")
                cursor.execute("ALTER TABLE ps_fts_new RENAME TO ps_fts")

                # Create simple insert trigger
                cursor.execute(insert_trigger_sql)

        if no_swap:
            self.stdout.write(self.style.SUCCESS('ps_fts_new created and backfilled. Not swapped (use --no-swap to inspect).'))
        else:
            self.stdout.write(self.style.SUCCESS("ps_fts rebuilt with prefix='" + prefix + f"', remove_diacritics={remove_diacritics} and insert trigger created."))


