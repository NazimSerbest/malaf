from django.core.management.base import BaseCommand
from django.db import connection, transaction


INDEX_SQL = [
    "CREATE INDEX IF NOT EXISTS idx_core_ps_author ON core_ps(author)",
    "CREATE INDEX IF NOT EXISTS idx_core_ps_title ON core_ps(title)",
    "CREATE INDEX IF NOT EXISTS idx_core_ps_source ON core_ps(source)",
    "CREATE INDEX IF NOT EXISTS idx_core_ps_lang ON core_ps(lang)",
    "CREATE INDEX IF NOT EXISTS idx_core_ps_date ON core_ps(date)",
    "CREATE INDEX IF NOT EXISTS idx_core_ps_author_title ON core_ps(author, title)",
    # Cover ORDER BY used in admin to avoid filesorts/scans (removed 'name' to match current ORDER BY)
    "CREATE INDEX IF NOT EXISTS idx_core_ps_order_cover ON core_ps(author, title, passage_level1_number, passage_level2_number, passage_level3_number)",
]


FTS5_CREATE_SQL = (
    "CREATE VIRTUAL TABLE IF NOT EXISTS ps_fts USING fts5(\n"
    "  content_text,\n"
    "  content='core_ps',\n"
    "  content_rowid='id',\n"
    "  tokenize='unicode61'\n"
    ")"
)

FTS5_BACKFILL_SQL = (
    "INSERT INTO ps_fts(ps_fts, rowid, content_text)\n"
    "SELECT 'insert', id, content_text FROM core_ps"
)


class Command(BaseCommand):
    help = "Create performance indexes for core_ps and build SQLite FTS5 index for content_text."

    def add_arguments(self, parser):
        parser.add_argument('--skip-fts', action='store_true', help='Skip creating and backfilling FTS5 table')

    def handle(self, *args, **options):
        using_sqlite = connection.vendor == 'sqlite'

        with transaction.atomic():
            with connection.cursor() as cursor:
                for sql in INDEX_SQL:
                    cursor.execute(sql)

                if using_sqlite and not options.get('skip_fts'):
                    cursor.execute(FTS5_CREATE_SQL)
                    cursor.execute(FTS5_BACKFILL_SQL)

        self.stdout.write(self.style.SUCCESS('Indexes created successfully.'))
        if using_sqlite and not options.get('skip_fts'):
            self.stdout.write(self.style.SUCCESS('FTS5 table created and backfilled.'))

