# Generated manually to reorder UnifiedAnnotation fields
# This migration reorders fields in the UnifiedAnnotation table according to the specified order

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0066_add_disambiguated_morphology_field'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Create a new table with the desired field order
            CREATE TABLE core_unifiedannotation_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type VARCHAR(20) NOT NULL DEFAULT 'ps',
                source_id INTEGER NULL,
                source_name VARCHAR(500) NULL,
                language VARCHAR(10) NULL,
                snippet VARCHAR(255) NOT NULL,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                target_type VARCHAR(20) NOT NULL DEFAULT 'tag',
                target_id INTEGER NULL,
                target_name VARCHAR(500) NULL,
                ambi_lemma VARCHAR(1000) NULL,
                disambiguated_lemma VARCHAR(255) NULL,
                morphological_analysis VARCHAR(1000) NULL,
                disambiguated_morphology VARCHAR(1000) NULL,
                ambi_dependency TEXT NULL,
                disambiguated_dependency TEXT NULL,
                ambi_semantics TEXT NULL,
                disambiguated_semantics TEXT NULL,
                confidence REAL NOT NULL DEFAULT 1.0,
                created_by_id INTEGER NULL,
                created_at DATETIME NOT NULL,
                updated_by_id INTEGER NULL,
                updated_at DATETIME NOT NULL,
                annotation_type VARCHAR(20) NOT NULL DEFAULT 'Manual',
                FOREIGN KEY (created_by_id) REFERENCES auth_user (id),
                FOREIGN KEY (updated_by_id) REFERENCES auth_user (id)
            );
            """,
            reverse_sql="""
            -- Reverse operation - recreate table with original field order
            CREATE TABLE core_unifiedannotation_original (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type VARCHAR(20) NOT NULL DEFAULT 'ps',
                source_id INTEGER NULL,
                source_name VARCHAR(500) NULL,
                target_type VARCHAR(20) NOT NULL DEFAULT 'tag',
                target_id INTEGER NULL,
                target_name VARCHAR(500) NULL,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                snippet VARCHAR(255) NOT NULL,
                annotation_type VARCHAR(20) NOT NULL DEFAULT 'Manual',
                confidence REAL NOT NULL DEFAULT 1.0,
                ambi_lemma VARCHAR(1000) NULL,
                disambiguated_lemma VARCHAR(255) NULL,
                morphological_analysis VARCHAR(1000) NULL,
                disambiguated_morphology VARCHAR(1000) NULL,
                ambi_dependency TEXT NULL,
                disambiguated_dependency TEXT NULL,
                ambi_semantics TEXT NULL,
                disambiguated_semantics TEXT NULL,
                language VARCHAR(10) NULL,
                created_at DATETIME NOT NULL,
                created_by_id INTEGER NULL,
                updated_at DATETIME NOT NULL,
                updated_by_id INTEGER NULL,
                FOREIGN KEY (created_by_id) REFERENCES auth_user (id),
                FOREIGN KEY (updated_by_id) REFERENCES auth_user (id)
            );
            """
        ),
        migrations.RunSQL(
            sql="""
            -- Copy data from old table to new table with correct field mapping
            INSERT INTO core_unifiedannotation_new (
                id, source_type, source_id, source_name, language, snippet, 
                start_offset, end_offset, target_type, target_id, target_name,
                ambi_lemma, disambiguated_lemma, morphological_analysis, 
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, confidence,
                created_by_id, created_at, updated_by_id, updated_at, annotation_type
            )
            SELECT 
                id, source_type, source_id, source_name, language, snippet,
                start_offset, end_offset, target_type, target_id, target_name,
                ambi_lemma, disambiguated_lemma, morphological_analysis,
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, confidence,
                created_by_id, created_at, updated_by_id, updated_at, annotation_type
            FROM core_unifiedannotation;
            """,
            reverse_sql="""
            -- Reverse data copy
            INSERT INTO core_unifiedannotation_original (
                id, source_type, source_id, source_name, target_type, target_id, target_name,
                start_offset, end_offset, snippet, annotation_type, confidence,
                ambi_lemma, disambiguated_lemma, morphological_analysis,
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, language,
                created_at, created_by_id, updated_at, updated_by_id
            )
            SELECT 
                id, source_type, source_id, source_name, target_type, target_id, target_name,
                start_offset, end_offset, snippet, annotation_type, confidence,
                ambi_lemma, disambiguated_lemma, morphological_analysis,
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, language,
                created_at, created_by_id, updated_at, updated_by_id
            FROM core_unifiedannotation_new;
            """
        ),
        migrations.RunSQL(
            sql="""
            -- Drop the old table and rename the new one
            DROP TABLE core_unifiedannotation;
            ALTER TABLE core_unifiedannotation_new RENAME TO core_unifiedannotation;
            """,
            reverse_sql="""
            -- Reverse table operations
            DROP TABLE core_unifiedannotation;
            ALTER TABLE core_unifiedannotation_original RENAME TO core_unifiedannotation;
            """
        ),
        migrations.RunSQL(
            sql="""
            -- Recreate indexes with the new table structure
            CREATE INDEX ua_src_tid_start_idx ON core_unifiedannotation (source_type, source_id, start_offset);
            CREATE INDEX ua_src_tname_start_idx ON core_unifiedannotation (source_type, source_name, start_offset);
            CREATE INDEX unified_ann_tgt_type_id_idx ON core_unifiedannotation (target_type, target_id);
            CREATE INDEX unified_ann_tgt_type_name_idx ON core_unifiedannotation (target_type, target_name);
            CREATE INDEX ua_src_tgt_target_idx ON core_unifiedannotation (source_type, target_type, target_id);
            CREATE INDEX ua_src_tgt_source_idx ON core_unifiedannotation (source_type, target_type, source_id);
            CREATE INDEX ua_annotation_type_idx ON core_unifiedannotation (annotation_type);
            CREATE INDEX ua_confidence_idx ON core_unifiedannotation (confidence);
            CREATE INDEX ua_created_at_idx ON core_unifiedannotation (created_at);
            CREATE INDEX ua_updated_at_idx ON core_unifiedannotation (updated_at);
            CREATE INDEX ua_language_idx ON core_unifiedannotation (language);
            CREATE INDEX ua_ambi_lemma_idx ON core_unifiedannotation (ambi_lemma);
            CREATE INDEX ua_disambiguated_lemma_idx ON core_unifiedannotation (disambiguated_lemma);
            """,
            reverse_sql="""
            -- Drop indexes (they will be recreated by Django's model system)
            DROP INDEX IF EXISTS ua_src_tid_start_idx;
            DROP INDEX IF EXISTS ua_src_tname_start_idx;
            DROP INDEX IF EXISTS unified_ann_tgt_type_id_idx;
            DROP INDEX IF EXISTS unified_ann_tgt_type_name_idx;
            DROP INDEX IF EXISTS ua_src_tgt_target_idx;
            DROP INDEX IF EXISTS ua_src_tgt_source_idx;
            DROP INDEX IF EXISTS ua_annotation_type_idx;
            DROP INDEX IF EXISTS ua_confidence_idx;
            DROP INDEX IF EXISTS ua_created_at_idx;
            DROP INDEX IF EXISTS ua_updated_at_idx;
            DROP INDEX IF EXISTS ua_language_idx;
            DROP INDEX IF EXISTS ua_ambi_lemma_idx;
            DROP INDEX IF EXISTS ua_disambiguated_lemma_idx;
            """
        ),
    ]

# This migration reorders fields in the UnifiedAnnotation table according to the specified order

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0066_add_disambiguated_morphology_field'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Create a new table with the desired field order
            CREATE TABLE core_unifiedannotation_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type VARCHAR(20) NOT NULL DEFAULT 'ps',
                source_id INTEGER NULL,
                source_name VARCHAR(500) NULL,
                language VARCHAR(10) NULL,
                snippet VARCHAR(255) NOT NULL,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                target_type VARCHAR(20) NOT NULL DEFAULT 'tag',
                target_id INTEGER NULL,
                target_name VARCHAR(500) NULL,
                ambi_lemma VARCHAR(1000) NULL,
                disambiguated_lemma VARCHAR(255) NULL,
                morphological_analysis VARCHAR(1000) NULL,
                disambiguated_morphology VARCHAR(1000) NULL,
                ambi_dependency TEXT NULL,
                disambiguated_dependency TEXT NULL,
                ambi_semantics TEXT NULL,
                disambiguated_semantics TEXT NULL,
                confidence REAL NOT NULL DEFAULT 1.0,
                created_by_id INTEGER NULL,
                created_at DATETIME NOT NULL,
                updated_by_id INTEGER NULL,
                updated_at DATETIME NOT NULL,
                annotation_type VARCHAR(20) NOT NULL DEFAULT 'Manual',
                FOREIGN KEY (created_by_id) REFERENCES auth_user (id),
                FOREIGN KEY (updated_by_id) REFERENCES auth_user (id)
            );
            """,
            reverse_sql="""
            -- Reverse operation - recreate table with original field order
            CREATE TABLE core_unifiedannotation_original (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_type VARCHAR(20) NOT NULL DEFAULT 'ps',
                source_id INTEGER NULL,
                source_name VARCHAR(500) NULL,
                target_type VARCHAR(20) NOT NULL DEFAULT 'tag',
                target_id INTEGER NULL,
                target_name VARCHAR(500) NULL,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                snippet VARCHAR(255) NOT NULL,
                annotation_type VARCHAR(20) NOT NULL DEFAULT 'Manual',
                confidence REAL NOT NULL DEFAULT 1.0,
                ambi_lemma VARCHAR(1000) NULL,
                disambiguated_lemma VARCHAR(255) NULL,
                morphological_analysis VARCHAR(1000) NULL,
                disambiguated_morphology VARCHAR(1000) NULL,
                ambi_dependency TEXT NULL,
                disambiguated_dependency TEXT NULL,
                ambi_semantics TEXT NULL,
                disambiguated_semantics TEXT NULL,
                language VARCHAR(10) NULL,
                created_at DATETIME NOT NULL,
                created_by_id INTEGER NULL,
                updated_at DATETIME NOT NULL,
                updated_by_id INTEGER NULL,
                FOREIGN KEY (created_by_id) REFERENCES auth_user (id),
                FOREIGN KEY (updated_by_id) REFERENCES auth_user (id)
            );
            """
        ),
        migrations.RunSQL(
            sql="""
            -- Copy data from old table to new table with correct field mapping
            INSERT INTO core_unifiedannotation_new (
                id, source_type, source_id, source_name, language, snippet, 
                start_offset, end_offset, target_type, target_id, target_name,
                ambi_lemma, disambiguated_lemma, morphological_analysis, 
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, confidence,
                created_by_id, created_at, updated_by_id, updated_at, annotation_type
            )
            SELECT 
                id, source_type, source_id, source_name, language, snippet,
                start_offset, end_offset, target_type, target_id, target_name,
                ambi_lemma, disambiguated_lemma, morphological_analysis,
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, confidence,
                created_by_id, created_at, updated_by_id, updated_at, annotation_type
            FROM core_unifiedannotation;
            """,
            reverse_sql="""
            -- Reverse data copy
            INSERT INTO core_unifiedannotation_original (
                id, source_type, source_id, source_name, target_type, target_id, target_name,
                start_offset, end_offset, snippet, annotation_type, confidence,
                ambi_lemma, disambiguated_lemma, morphological_analysis,
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, language,
                created_at, created_by_id, updated_at, updated_by_id
            )
            SELECT 
                id, source_type, source_id, source_name, target_type, target_id, target_name,
                start_offset, end_offset, snippet, annotation_type, confidence,
                ambi_lemma, disambiguated_lemma, morphological_analysis,
                disambiguated_morphology, ambi_dependency, disambiguated_dependency,
                ambi_semantics, disambiguated_semantics, language,
                created_at, created_by_id, updated_at, updated_by_id
            FROM core_unifiedannotation_new;
            """
        ),
        migrations.RunSQL(
            sql="""
            -- Drop the old table and rename the new one
            DROP TABLE core_unifiedannotation;
            ALTER TABLE core_unifiedannotation_new RENAME TO core_unifiedannotation;
            """,
            reverse_sql="""
            -- Reverse table operations
            DROP TABLE core_unifiedannotation;
            ALTER TABLE core_unifiedannotation_original RENAME TO core_unifiedannotation;
            """
        ),
        migrations.RunSQL(
            sql="""
            -- Recreate indexes with the new table structure
            CREATE INDEX ua_src_tid_start_idx ON core_unifiedannotation (source_type, source_id, start_offset);
            CREATE INDEX ua_src_tname_start_idx ON core_unifiedannotation (source_type, source_name, start_offset);
            CREATE INDEX unified_ann_tgt_type_id_idx ON core_unifiedannotation (target_type, target_id);
            CREATE INDEX unified_ann_tgt_type_name_idx ON core_unifiedannotation (target_type, target_name);
            CREATE INDEX ua_src_tgt_target_idx ON core_unifiedannotation (source_type, target_type, target_id);
            CREATE INDEX ua_src_tgt_source_idx ON core_unifiedannotation (source_type, target_type, source_id);
            CREATE INDEX ua_annotation_type_idx ON core_unifiedannotation (annotation_type);
            CREATE INDEX ua_confidence_idx ON core_unifiedannotation (confidence);
            CREATE INDEX ua_created_at_idx ON core_unifiedannotation (created_at);
            CREATE INDEX ua_updated_at_idx ON core_unifiedannotation (updated_at);
            CREATE INDEX ua_language_idx ON core_unifiedannotation (language);
            CREATE INDEX ua_ambi_lemma_idx ON core_unifiedannotation (ambi_lemma);
            CREATE INDEX ua_disambiguated_lemma_idx ON core_unifiedannotation (disambiguated_lemma);
            """,
            reverse_sql="""
            -- Drop indexes (they will be recreated by Django's model system)
            DROP INDEX IF EXISTS ua_src_tid_start_idx;
            DROP INDEX IF EXISTS ua_src_tname_start_idx;
            DROP INDEX IF EXISTS unified_ann_tgt_type_id_idx;
            DROP INDEX IF EXISTS unified_ann_tgt_type_name_idx;
            DROP INDEX IF EXISTS ua_src_tgt_target_idx;
            DROP INDEX IF EXISTS ua_src_tgt_source_idx;
            DROP INDEX IF EXISTS ua_annotation_type_idx;
            DROP INDEX IF EXISTS ua_confidence_idx;
            DROP INDEX IF EXISTS ua_created_at_idx;
            DROP INDEX IF EXISTS ua_updated_at_idx;
            DROP INDEX IF EXISTS ua_language_idx;
            DROP INDEX IF EXISTS ua_ambi_lemma_idx;
            DROP INDEX IF EXISTS ua_disambiguated_lemma_idx;
            """
        ),
    ]
