from django.db import migrations


def apply_sqlite_fix(apps, schema_editor):
    # Add missing generic source columns if they don't exist
    cursor = schema_editor.connection.cursor()

    # Helper to check column existence
    def column_exists(table, col):
        cursor.execute(f"PRAGMA table_info('{table}')")
        return any(row[1] == col for row in cursor.fetchall())

    table = 'core_unifiedannotation'

    # Add columns
    if not column_exists(table, 'source_type'):
        cursor.execute("ALTER TABLE core_unifiedannotation ADD COLUMN source_type varchar(20)")
    if not column_exists(table, 'source_id'):
        cursor.execute("ALTER TABLE core_unifiedannotation ADD COLUMN source_id integer")
    if not column_exists(table, 'source_name'):
        cursor.execute("ALTER TABLE core_unifiedannotation ADD COLUMN source_name varchar(500)")

    # Backfill source_* from old columns where available
    cursor.execute(
        """
        UPDATE core_unifiedannotation
        SET source_type = (
                CASE
                    WHEN source_ps_id IS NOT NULL THEN 'ps'
                    WHEN source_qu_id IS NOT NULL THEN 'qu'
                    WHEN source_tag_id IS NOT NULL THEN 'tag'
                    ELSE source_type
                END
            ),
            source_id = (
                CASE
                    WHEN source_ps_id IS NOT NULL THEN source_ps_id
                    WHEN source_qu_id IS NOT NULL THEN source_qu_id
                    WHEN source_tag_id IS NOT NULL THEN source_tag_id
                    ELSE source_id
                END
            ),
            source_name = (
                CASE
                    WHEN source_ps_name IS NOT NULL THEN source_ps_name
                    WHEN source_qu_name IS NOT NULL THEN source_qu_name
                    WHEN source_tag_name IS NOT NULL THEN source_tag_name
                    ELSE source_name
                END
            )
        """
    )

    # Drop the six requested legacy FK columns (SQLite supports DROP COLUMN in recent versions)
    for col in (
        'source_ps_id', 'source_qu_id', 'source_tag_id',
        'target_ps_id', 'target_qu_id', 'target_tag_id',
    ):
        if column_exists(table, col):
            try:
                cursor.execute(f"ALTER TABLE core_unifiedannotation DROP COLUMN {col}")
            except Exception:
                # As a fallback, ignore if DROP COLUMN unsupported; user can vacuum later
                pass


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0039_recreate_unified_annotation'),
    ]

    operations = [
        migrations.RunPython(apply_sqlite_fix, reverse_code=migrations.RunPython.noop),
    ]


