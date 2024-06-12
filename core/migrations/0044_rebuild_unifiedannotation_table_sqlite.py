from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0043_fix_unifiedannotation_sqlite'),
    ]

    operations = [
        migrations.RunSQL(
            sql=(
                # Create new table without legacy columns
                """
                CREATE TABLE IF NOT EXISTS core_unifiedannotation_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
                    source_type varchar(20),
                    source_id integer,
                    source_name varchar(500),
                    target_type varchar(20) NOT NULL,
                    target_id integer,
                    target_name varchar(500),
                    start_offset INTEGER NOT NULL,
                    end_offset INTEGER NOT NULL,
                    snippet varchar(255) NOT NULL,
                    annotation_type varchar(50) NOT NULL,
                    confidence REAL NOT NULL,
                    created_at datetime NOT NULL,
                    created_by_id INTEGER,
                    updated_at datetime NOT NULL,
                    updated_by_id INTEGER
                );
                """
                
                # Copy data into new table from existing columns
                """
                INSERT INTO core_unifiedannotation_new (
                    id, source_type, source_id, source_name,
                    target_type, target_id, target_name,
                    start_offset, end_offset, snippet,
                    annotation_type, confidence,
                    created_at, created_by_id,
                    updated_at, updated_by_id
                )
                SELECT
                    id, source_type, source_id, source_name,
                    target_type, target_id, target_name,
                    start_offset, end_offset, snippet,
                    annotation_type, confidence,
                    created_at, created_by_id,
                    updated_at, updated_by_id
                FROM core_unifiedannotation;
                """
                
                # Drop old table and rename new table
                """
                DROP TABLE core_unifiedannotation;
                ALTER TABLE core_unifiedannotation_new RENAME TO core_unifiedannotation;
                """
                
                # Recreate minimal indexes used by code
                """
                CREATE INDEX IF NOT EXISTS ua_src_tid_start_idx ON core_unifiedannotation (source_type, source_id, start_offset);
                CREATE INDEX IF NOT EXISTS ua_src_tname_start_idx ON core_unifiedannotation (source_type, source_name, start_offset);
                CREATE INDEX IF NOT EXISTS unified_ann_tgt_type_id_idx ON core_unifiedannotation (target_type, target_id);
                CREATE INDEX IF NOT EXISTS unified_ann_tgt_type_name_idx ON core_unifiedannotation (target_type, target_name);
                CREATE INDEX IF NOT EXISTS unified_ann_type_idx ON core_unifiedannotation (annotation_type);
                CREATE INDEX IF NOT EXISTS unified_ann_created_idx ON core_unifiedannotation (created_at);
                """
            ),
            reverse_sql=migrations.RunSQL.noop,
        )
    ]


