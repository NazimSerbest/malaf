#!/usr/bin/env python3
"""
Script to update UserActivityLog table schema to make user_id nullable
"""
import sqlite3
import os

def update_schema():
    db_path = 'db.sqlite3'

    if not os.path.exists(db_path):
        print(f"Database file {db_path} not found")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Start transaction
        cursor.execute('BEGIN TRANSACTION;')

        # Create new table with updated schema
        cursor.execute('''
            CREATE TABLE core_useractivitylog_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action VARCHAR(20) NOT NULL,
                ip_address VARCHAR(39),
                country VARCHAR(100),
                user_agent TEXT,
                url VARCHAR(200),
                details TEXT,
                session_key VARCHAR(40),
                timestamp DATETIME NOT NULL,
                user_id INTEGER REFERENCES auth_user(id) ON DELETE CASCADE
            );
        ''')

        # Copy all existing data
        cursor.execute('''
            INSERT INTO core_useractivitylog_new
            SELECT id, action, ip_address, country, user_agent, url, details, session_key, timestamp, user_id
            FROM core_useractivitylog;
        ''')

        # Drop old table
        cursor.execute('DROP TABLE core_useractivitylog;')

        # Rename new table
        cursor.execute('ALTER TABLE core_useractivitylog_new RENAME TO core_useractivitylog;')

        # Recreate indexes
        cursor.execute('CREATE INDEX user_activity_user_ts_idx ON core_useractivitylog (user_id, timestamp DESC);')
        cursor.execute('CREATE INDEX user_activity_action_ts_idx ON core_useractivitylog (action, timestamp DESC);')
        cursor.execute('CREATE INDEX user_activity_ip_idx ON core_useractivitylog (ip_address);')
        cursor.execute('CREATE INDEX user_activity_country_idx ON core_useractivitylog (country);')

        # Commit transaction
        conn.commit()
        print("Schema update completed successfully!")

    except Exception as e:
        conn.rollback()
        print(f"Error updating schema: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    update_schema()
