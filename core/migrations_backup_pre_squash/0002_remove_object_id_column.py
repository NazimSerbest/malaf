# Generated manually to remove object_id column

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Create new table without object_id column
            CREATE TABLE core_tag_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code varchar(100) NOT NULL UNIQUE,
                name varchar(255) NOT NULL,
                fileable_under varchar(255) NULL,
                rgb varchar(255) NULL,
                url varchar(200) NULL
            );
            
            -- Copy data from old table to new table
            INSERT INTO core_tag_new (id, code, name, fileable_under, rgb, url)
            SELECT id, code, name, fileable_under, rgb, url FROM core_tag;
            
            -- Drop old table
            DROP TABLE core_tag;
            
            -- Rename new table to original name
            ALTER TABLE core_tag_new RENAME TO core_tag;
            """,
            reverse_sql="""
            -- Create table with object_id column for rollback
            CREATE TABLE core_tag_old (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code varchar(100) NOT NULL UNIQUE,
                name varchar(255) NOT NULL,
                fileable_under varchar(255) NULL,
                rgb varchar(255) NULL,
                url varchar(200) NULL,
                object_id varchar(100) NOT NULL DEFAULT ""
            );
            
            -- Copy data back
            INSERT INTO core_tag_old (id, code, name, fileable_under, rgb, url, object_id)
            SELECT id, code, name, fileable_under, rgb, url, code FROM core_tag;
            
            -- Drop new table
            DROP TABLE core_tag;
            
            -- Rename old table back
            ALTER TABLE core_tag_old RENAME TO core_tag;
            """,
        ),
    ]
