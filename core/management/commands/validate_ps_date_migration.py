from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import PS
from core.utils.date_utils import get_ps_date_range_info

class Command(BaseCommand):
    help = 'Validate PS date field migration with sample checking'

    def add_arguments(self, parser):
        parser.add_argument(
            '--sample-size',
            type=int,
            default=1000,
            help='Number of records to sample for validation'
        )
        parser.add_argument(
            '--fix-errors',
            action='store_true',
            help='Attempt to fix any validation errors found'
        )

    def handle(self, *args, **options):
        sample_size = options['sample_size']
        fix_errors = options['fix_errors']

        self.stdout.write(
            self.style.SUCCESS(
                f'Starting PS date field migration validation (sample size: {sample_size})'
            )
        )

        # Sample records that have both old and new data
        sample = PS.objects.filter(
            century_earliest__isnull=False,
            date_earliest_iso__isnull=False
        ).only(
            'id', 'century_earliest', 'century_latest',
            'date_earliest_iso', 'date_earliest_num', 'date_latest_iso', 'date_latest_num'
        )[:sample_size]

        if not sample:
            self.stdout.write(
                self.style.WARNING(
                    'No records found with both old and new date fields populated. '
                    'Migration may not have run yet.'
                )
            )
            return

        total_checked = 0
        total_correct = 0
        errors_found = []

        for ps in sample:
            expected = self._calculate_expected_dates(ps)
            actual = self._get_actual_dates(ps)

            if expected == actual:
                total_correct += 1
            else:
                error_msg = (
                    f'PS {ps.id}: Expected {expected}, got {actual}'
                )
                errors_found.append((ps.id, expected, actual))
                self.stdout.write(
                    self.style.ERROR(error_msg)
                )

            total_checked += 1

        success_rate = (total_correct / total_checked) * 100

        self.stdout.write(
            self.style.SUCCESS(
                f'\nValidation complete: {total_correct}/{total_checked} correct ({success_rate:.1f}%)'
            )
        )

        if errors_found and fix_errors:
            self.stdout.write(
                self.style.WARNING(f'Attempting to fix {len(errors_found)} errors...')
            )
            self._fix_errors(errors_found)

        if success_rate < 95.0:
            self.stdout.write(
                self.style.ERROR(
                    f'Validation failed: Success rate {success_rate:.1f}% is below 95% threshold'
                )
            )
            return 1
        else:
            self.stdout.write(
                self.style.SUCCESS('Validation passed!')
            )

    def _calculate_expected_dates(self, ps):
        """Calculate expected values using the same logic as migration"""
        try:
            earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain = get_ps_date_range_info(ps)
            return {
                'earliest_iso': earliest_iso,
                'earliest_num': earliest_numeric,
                'latest_iso': latest_iso,
                'latest_num': latest_numeric
            }
        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f'Error calculating expected dates for PS {ps.id}: {e}')
            )
            return None

    def _get_actual_dates(self, ps):
        """Get actual values from database"""
        return {
            'earliest_iso': ps.date_earliest_iso,
            'earliest_num': ps.date_earliest_num,
            'latest_iso': ps.date_latest_iso,
            'latest_num': ps.date_latest_num
        }

    def _fix_errors(self, errors_found):
        """Attempt to fix validation errors"""
        fixed_count = 0

        for ps_id, expected, actual in errors_found:
            try:
                with transaction.atomic():
                    ps = PS.objects.get(id=ps_id)

                    # Recalculate using the same logic
                    earliest_iso, earliest_numeric, latest_iso, latest_numeric, is_certain = get_ps_date_range_info(ps)

                    # Update the fields
                    ps.date_earliest_iso = earliest_iso
                    ps.date_earliest_num = earliest_numeric
                    ps.date_latest_iso = latest_iso
                    ps.date_latest_num = latest_numeric
                    ps.save()

                    fixed_count += 1

                    if fixed_count % 100 == 0:
                        self.stdout.write(f'Fixed {fixed_count} records...')

            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Failed to fix PS {ps_id}: {e}')
                )

        self.stdout.write(
            self.style.SUCCESS(f'Successfully fixed {fixed_count} records')
        )


