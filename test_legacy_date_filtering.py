#!/usr/bin/env python3
"""
Test suite for legacy date field filtering functionality
Validates current behavior before migrating to new date fields
"""

import os
import sys
import django
import unittest
from datetime import datetime, timedelta

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
sys.path.insert(0, '/Users/nazim/malaf_0.4')
django.setup()

from django.test import TestCase
from django.db.models import Q
from core.models import PS


class LegacyDateFilteringTestCase(TestCase):
    """Test legacy date filtering functionality before migration"""

    def setUp(self):
        """Set up test data - use existing database state"""
        # Get sample records from existing database to test with
        self.cicero_records = PS.objects.filter(
            author__icontains="Cicero",
            date_earliest_num__isnull=False
        )[:1]  # Just get one for testing

        self.virgil_records = PS.objects.filter(
            author__icontains="Virgil",
            date_earliest_num__isnull=False
        )[:1]

        self.augustine_records = PS.objects.filter(
            author__icontains="Augustinus",
            date_earliest_num__isnull=False
        )[:1]

    def test_legacy_vs_new_field_consistency(self):
        """Test that legacy and new fields produce consistent results"""

        # Get a sample of records that have both legacy and new date fields
        sample_records = PS.objects.filter(
            century_earliest_num__isnull=False,
            date_earliest_num__isnull=False,
            century_latest_num__isnull=False,
            date_latest_num__isnull=False
        )[:100]  # Test with a sample

        # For each record, verify that filtering with legacy vs new fields
        # would include/exclude the same records for date range queries
        for record in sample_records:
            earliest_legacy = record.century_earliest_num
            latest_legacy = record.century_latest_num
            earliest_new = record.date_earliest_num
            latest_new = record.date_latest_num

            # Test various date ranges that should include this record
            test_ranges = [
                (earliest_legacy - 10, latest_legacy + 10),  # Wider range
                (earliest_legacy, latest_legacy),            # Exact range
                (earliest_legacy + 1, latest_legacy - 1),    # Narrower range
            ]

            for from_year, to_year in test_ranges:
                # Legacy field filtering
                legacy_included = (
                    earliest_legacy <= to_year and
                    latest_legacy >= from_year
                )

                # New field filtering (convert to same precision)
                new_included = (
                    earliest_new <= (to_year * 100000000) and
                    latest_new >= (from_year * 100000000)
                )

                # They should be consistent
                self.assertEqual(legacy_included, new_included,
                    f"Inconsistent filtering for record {record.id}: "
                    f"legacy({earliest_legacy}, {latest_legacy}) vs "
                    f"new({earliest_new}, {latest_new}) for range ({from_year}, {to_year})")

    def test_database_has_date_fields(self):
        """Verify that the database has both legacy and new date fields populated"""
        total_records = PS.objects.count()
        with_legacy_dates = PS.objects.filter(
            century_earliest_num__isnull=False,
            century_latest_num__isnull=False
        ).count()
        with_new_dates = PS.objects.filter(
            date_earliest_num__isnull=False,
            date_latest_num__isnull=False
        ).count()

        # Should have significant coverage (adjusted expectations based on actual data)
        self.assertGreater(with_legacy_dates / total_records, 0.7, "Legacy date coverage too low")
        self.assertGreater(with_new_dates / total_records, 0.75, "New date coverage too low")

        print(f"Database date coverage: {with_legacy_dates}/{total_records} legacy, {with_new_dates}/{total_records} new")

    def test_filtering_performance_baseline(self):
        """Establish performance baseline for current filtering approach"""

        import time

        # Test query performance with legacy fields
        start_time = time.time()
        result = PS.objects.filter(
            century_earliest_num__lte=100,
            century_latest_num__gte=-100
        )[:1000]  # Limit for performance
        legacy_time = time.time() - start_time

        # Test equivalent query with new fields
        start_time = time.time()
        result = PS.objects.filter(
            date_earliest_num__lte=10012312359,
            date_latest_num__gte=-10001010000
        )[:1000]  # Limit for performance
        new_time = time.time() - start_time

        print(f"Legacy field query time: {legacy_time:.3f}s")
        print(f"New field query time: {new_time:.3f}s")
        print(f"Performance ratio: {new_time/legacy_time:.2f}x")

        # Performance should be comparable (within 2x)
        self.assertLess(new_time / legacy_time, 2.0, "New fields significantly slower")


if __name__ == '__main__':
    unittest.main()
