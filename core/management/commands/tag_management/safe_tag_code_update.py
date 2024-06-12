from django.core.management.base import BaseCommand
from core.models import Tag, PS, QU
import re
import shutil
import os
from datetime import datetime
from django.db import transaction
from django.conf import settings


class Command(BaseCommand):
    help = 'Safely update Tag codes to new format (00 + Name) with automatic backup and verification'

    def add_arguments(self, parser):
        parser.add_argument(
            '--skip-backup',
            action='store_true',
            help='Skip the backup step (not recommended)',
        )
        parser.add_argument(
            '--backup-dir',
            type=str,
            default='backups',
            help='Directory to store backups (default: backups)',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Skip all confirmations (use with extreme caution)',
        )

    def create_backup(self, backup_dir):
        """Create a timestamped backup of the database"""
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f'db_backup_before_tag_update_{timestamp}.sqlite3'
        backup_path = os.path.join(backup_dir, backup_filename)
        
        # Get the database file path
        db_path = settings.DATABASES['default']['NAME']
        if isinstance(db_path, str):
            db_path = os.path.join(settings.BASE_DIR, db_path)
        
        # Copy the database file
        shutil.copy2(db_path, backup_path)
        
        self.stdout.write(
            self.style.SUCCESS(f"✅ Database backup created: {backup_path}")
        )
        return backup_path

    def confirm_backup(self, backup_path):
        """Ask user to confirm backup was created successfully"""
        self.stdout.write("\n" + "="*60)
        self.stdout.write("🔒 SAFETY CHECK: Database Backup")
        self.stdout.write("="*60)
        self.stdout.write(f"Backup file: {backup_path}")
        self.stdout.write(f"Backup size: {os.path.getsize(backup_path)} bytes")
        self.stdout.write(f"Created at: {datetime.fromtimestamp(os.path.getctime(backup_path))}")
        
        # Verify backup is readable
        try:
            import sqlite3
            conn = sqlite3.connect(backup_path)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM core_tag")
            tag_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM core_ps")
            ps_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM core_qu")
            qu_count = cursor.fetchone()[0]
            conn.close()
            
            self.stdout.write(f"✅ Backup verification successful:")
            self.stdout.write(f"   - Tags: {tag_count}")
            self.stdout.write(f"   - PS records: {ps_count}")
            self.stdout.write(f"   - QU records: {qu_count}")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Backup verification failed: {e}")
            )
            return False
        
        return True

    def analyze_changes(self):
        """Analyze what changes will be made"""
        self.stdout.write("\n" + "="*60)
        self.stdout.write("📊 ANALYSIS: What Will Be Changed")
        self.stdout.write("="*60)
        
        tags = Tag.objects.all()
        code_mapping = {}
        
        # Generate mapping
        for tag in tags:
            old_code = tag.code
            new_code = f"00{tag.name}"
            code_mapping[old_code] = new_code
        
        # Show sample changes
        self.stdout.write(f"Total tags to update: {len(code_mapping)}")
        self.stdout.write("\nSample changes:")
        for i, (old_code, new_code) in enumerate(list(code_mapping.items())[:5]):
            tag = Tag.objects.get(code=old_code)
            self.stdout.write(f"   {tag.name}: '{old_code}' → '{new_code}'")
        
        if len(code_mapping) > 5:
            self.stdout.write(f"   ... and {len(code_mapping) - 5} more")
        
        # Count affected PS and QU records
        ps_with_hyperlinks = PS.objects.filter(content_text__isnull=False).exclude(content_text='')
        qu_with_hyperlinks = QU.objects.filter(answer__isnull=False).exclude(answer='')
        
        ps_affected = 0
        qu_affected = 0
        
        for ps in ps_with_hyperlinks:
            for old_code in code_mapping.keys():
                if f"_{old_code}_" in ps.content_text:
                    ps_affected += 1
                    break
        
        for qu in qu_with_hyperlinks:
            for old_code in code_mapping.keys():
                if f"_{old_code}_" in qu.answer:
                    qu_affected += 1
                    break
        
        self.stdout.write(f"\nRecords with hyperlinks to update:")
        self.stdout.write(f"   - PS records: {ps_affected}")
        self.stdout.write(f"   - QU records: {qu_affected}")
        
        return code_mapping

    def confirm_changes(self, code_mapping):
        """Ask user to confirm the changes"""
        self.stdout.write("\n" + "="*60)
        self.stdout.write("⚠️  CONFIRMATION REQUIRED")
        self.stdout.write("="*60)
        self.stdout.write("This operation will:")
        self.stdout.write("1. Update all Tag codes to format '00' + Tag name")
        self.stdout.write("2. Update all hyperlinks in PS.content_text fields")
        self.stdout.write("3. Update all hyperlinks in QU.answer fields")
        self.stdout.write(f"\nTotal changes: {len(code_mapping)} tags")
        
        response = input("\nType 'YES I UNDERSTAND' to proceed: ")
        return response == 'YES I UNDERSTAND'

    def perform_update(self, code_mapping):
        """Perform the actual update"""
        self.stdout.write("\n" + "="*60)
        self.stdout.write("🔄 PERFORMING UPDATE")
        self.stdout.write("="*60)
        
        # Step 1: Update hyperlinks in PS.content_text
        self.stdout.write("Step 1: Updating hyperlinks in PS records...")
        ps_updated = 0
        ps_records = PS.objects.filter(content_text__isnull=False).exclude(content_text='')
        
        for ps in ps_records:
            original_text = ps.content_text
            updated_text = original_text
            
            for old_code, new_code in code_mapping.items():
                pattern = rf'_{re.escape(old_code)}_'
                replacement = f'_{new_code}_'
                updated_text = re.sub(pattern, replacement, updated_text)
            
            if updated_text != original_text:
                ps.content_text = updated_text
                ps.save()
                ps_updated += 1
        
        self.stdout.write(f"✅ Updated {ps_updated} PS records")
        
        # Step 2: Update hyperlinks in QU.answer
        self.stdout.write("Step 2: Updating hyperlinks in QU records...")
        qu_updated = 0
        qu_records = QU.objects.filter(answer__isnull=False).exclude(answer='')
        
        for qu in qu_records:
            original_answer = qu.answer
            updated_answer = original_answer
            
            for old_code, new_code in code_mapping.items():
                pattern = rf'_{re.escape(old_code)}_'
                replacement = f'_{new_code}_'
                updated_answer = re.sub(pattern, replacement, updated_answer)
            
            if updated_answer != original_answer:
                qu.answer = updated_answer
                qu.save()
                qu_updated += 1
        
        self.stdout.write(f"✅ Updated {qu_updated} QU records")
        
        # Step 3: Update Tag codes
        self.stdout.write("Step 3: Updating Tag codes...")
        with transaction.atomic():
            for tag in Tag.objects.all():
                old_code = tag.code
                new_code = f"00{tag.name}"
                tag.code = new_code
                tag.save()
        
        self.stdout.write(f"✅ Updated {len(code_mapping)} Tag codes")
        
        return ps_updated, qu_updated

    def verify_update(self, code_mapping):
        """Verify the update was successful"""
        self.stdout.write("\n" + "="*60)
        self.stdout.write("✅ VERIFICATION")
        self.stdout.write("="*60)
        
        # Check that all tags have new format
        tags_verified = 0
        for tag in Tag.objects.all():
            if tag.code.startswith('00'):
                tags_verified += 1
        
        self.stdout.write(f"Tags with new format: {tags_verified}/{Tag.objects.count()}")
        
        # Check that no old codes remain in hyperlinks
        ps_with_old_codes = 0
        qu_with_old_codes = 0
        
        for ps in PS.objects.filter(content_text__isnull=False).exclude(content_text=''):
            for old_code in code_mapping.keys():
                if f"_{old_code}_" in ps.content_text:
                    ps_with_old_codes += 1
                    break
        
        for qu in QU.objects.filter(answer__isnull=False).exclude(answer=''):
            for old_code in code_mapping.keys():
                if f"_{old_code}_" in qu.answer:
                    qu_with_old_codes += 1
                    break
        
        self.stdout.write(f"PS records with old codes: {ps_with_old_codes}")
        self.stdout.write(f"QU records with old codes: {qu_with_old_codes}")
        
        if ps_with_old_codes == 0 and qu_with_old_codes == 0:
            self.stdout.write(self.style.SUCCESS("🎉 All verifications passed!"))
            return True
        else:
            self.stdout.write(self.style.WARNING("⚠️  Some old codes may still exist"))
            return False

    def handle(self, *args, **options):
        skip_backup = options['skip_backup']
        backup_dir = options['backup_dir']
        force = options['force']
        
        self.stdout.write("🚀 SAFE TAG CODE UPDATE TOOL")
        self.stdout.write("="*60)
        self.stdout.write("This tool will safely update all Tag codes to the new format")
        self.stdout.write("and update all related hyperlinks in PS and QU records.")
        
        # Step 1: Create backup
        if not skip_backup:
            self.stdout.write("\n📦 Creating database backup...")
            backup_path = self.create_backup(backup_dir)
            
            if not self.confirm_backup(backup_path):
                self.stdout.write(
                    self.style.ERROR("❌ Backup verification failed. Aborting.")
                )
                return
        else:
            self.stdout.write(self.style.WARNING("⚠️  Skipping backup (not recommended)"))
            backup_path = None
        
        # Step 2: Analyze changes
        code_mapping = self.analyze_changes()
        
        if not code_mapping:
            self.stdout.write(self.style.WARNING("No tags to update."))
            return
        
        # Step 3: Confirm changes
        if not force:
            if not self.confirm_changes(code_mapping):
                self.stdout.write(self.style.SUCCESS("Operation cancelled by user."))
                return
        
        # Step 4: Perform update
        try:
            ps_updated, qu_updated = self.perform_update(code_mapping)
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Update failed: {e}")
            )
            if backup_path:
                self.stdout.write(
                    self.style.WARNING(
                        f"To restore from backup: cp {backup_path} db.sqlite3"
                    )
                )
            return
        
        # Step 5: Verify update
        verification_passed = self.verify_update(code_mapping)
        
        # Final summary
        self.stdout.write("\n" + "="*60)
        self.stdout.write("📋 FINAL SUMMARY")
        self.stdout.write("="*60)
        self.stdout.write(f"✅ Tags updated: {len(code_mapping)}")
        self.stdout.write(f"✅ PS records updated: {ps_updated}")
        self.stdout.write(f"✅ QU records updated: {qu_updated}")
        self.stdout.write(f"✅ Verification: {'PASSED' if verification_passed else 'ISSUES FOUND'}")
        
        if backup_path:
            self.stdout.write(f"\n💾 Backup available at: {backup_path}")
            self.stdout.write(f"To restore if needed: cp {backup_path} db.sqlite3")
        
        if verification_passed:
            self.stdout.write(self.style.SUCCESS("\n🎉 Update completed successfully!"))
        else:
            self.stdout.write(self.style.WARNING("\n⚠️  Update completed with potential issues."))
