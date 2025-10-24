from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.validators import RegexValidator, MinLengthValidator, MaxLengthValidator
from django.db.models import Index, UniqueConstraint, CheckConstraint, Q
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
import re
import datetime

# Create your models here.

class PS(models.Model):
    name = models.CharField(
        max_length=500,
        verbose_name="Name",
        blank=True,
        null=True,
        help_text="Auto-generated name combining Author.Title.Passage_Level1_Number.Passage_Level2_Number.Passage_Level3_Number"
    )
    author = models.CharField(
        max_length=255,
        verbose_name="Author",
        blank=True,
        null=True,
        help_text="Author of the passage"
    )
    title = models.CharField(
        max_length=255,
        verbose_name="Title",
        blank=True,
        null=True,
        help_text="Title of the work"
    )
    passage_level1 = models.CharField(
        max_length=255,
        verbose_name="Passage Level 1",
        blank=True,
        null=True,
        help_text="First level of passage hierarchy"
    )
    passage_level1_number = models.CharField(
        max_length=50,
        verbose_name="Passage Level 1 Number",
        blank=True,
        null=True,
        help_text="Number for first level passage"
    )
    passage_level2 = models.CharField(
        max_length=255,
        verbose_name="Passage Level 2",
        blank=True,
        null=True,
        help_text="Second level of passage hierarchy"
    )
    passage_level2_number = models.CharField(
        max_length=50,
        verbose_name="Passage Level 2 Number",
        blank=True,
        null=True,
        help_text="Number for second level passage"
    )
    passage_level3 = models.CharField(
        max_length=255,
        verbose_name="Passage Level 3",
        blank=True,
        null=True,
        help_text="Third level of passage hierarchy"
    )
    passage_level3_number = models.CharField(
        max_length=50,
        verbose_name="Passage Level 3 Number",
        blank=True,
        null=True,
        help_text="Number for third level passage"
    )
    content_text = models.TextField(
        verbose_name="Content Text",
        blank=True,
        null=True,
        help_text="Main content text of the passage"
    )
    source = models.CharField(
        max_length=500,
        verbose_name="Source",
        blank=True,
        null=True,
        help_text="Source of the passage"
    )
    lang = models.CharField(
        max_length=10,
        verbose_name="Language",
        blank=True,
        null=True,
        help_text="Language code of the passage"
    )
    date = models.CharField(
        max_length=50,
        verbose_name="Date",
        blank=True,
        null=True,
        help_text="Date expression (e.g., c., ?, B.C., A.D., ranges)"
    )
    century_earliest = models.CharField(
        max_length=16,
        verbose_name="Century Earliest",
        blank=True,
        null=True,
        help_text="Earliest year (with ? if uncertain), derived from date"
    )
    # Numeric version of century_earliest for fast ordering/filtering
    century_earliest_num = models.IntegerField(
        verbose_name="Century Earliest (numeric)",
        blank=True,
        null=True,
        help_text="Numeric form of earliest year (BC negative, AD positive); empty if unknown"
    )
    century_latest = models.CharField(
        max_length=16,
        verbose_name="Century Latest",
        blank=True,
        null=True,
        help_text="Latest year (with ? if uncertain), derived from date"
    )
    form = models.CharField(
        max_length=10,
        verbose_name="Form",
        blank=True,
        null=True,
        choices=[
            ('Verse', 'Verse'),
        ],
        help_text="Form of the work (Verse or empty for prose)"
    )
    
    class Meta:
        verbose_name = "PS"
        verbose_name_plural = "PS"
        ordering = ['date', 'author', 'title', 'passage_level1_number', 'passage_level2_number', 'passage_level3_number']
        indexes = [
            Index(fields=['name'], name='ps_name_idx'),
            Index(fields=['author'], name='ps_author_idx'),
            Index(fields=['title'], name='ps_title_idx'),
            Index(fields=['author', 'title'], name='ps_author_title_idx'),
            Index(fields=['passage_level1'], name='ps_passage_level1_idx'),
            Index(fields=['passage_level2'], name='ps_passage_level2_idx'),
            Index(fields=['passage_level3'], name='ps_passage_level3_idx'),
            Index(fields=['source'], name='ps_source_idx'),
            Index(fields=['lang'], name='ps_lang_idx'),
            Index(fields=['date'], name='ps_date_idx'),
            Index(fields=['form'], name='ps_form_idx'),
            Index(fields=['century_earliest'], name='ps_century_earliest_idx'),
            Index(fields=['century_earliest_num'], name='ps_century_earliest_num_idx'),
        ]
    
    def generate_name(self):
        """Generate the name field from Author|Title|Passage_Level1_Number.Passage_Level2_Number.Passage_Level3_Number

        We use '|' between Author and Title, and between Title and Passage_Level1_Number.
        Dots remain between passage levels.
        """
        author_part = []
        if self.author:
            author_part.append(self.author)
        if self.title:
            author_part.append(self.title)

        number_parts = []
        if self.passage_level1_number:
            number_parts.append(self.passage_level1_number)
        if self.passage_level2_number:
            number_parts.append(self.passage_level2_number)
        if self.passage_level3_number:
            number_parts.append(self.passage_level3_number)

        left = '|'.join(author_part) if author_part else ''
        right = '.'.join(number_parts) if number_parts else ''

        if left and right:
            return f"{left}|{right}"
        return left or right
    
    def save(self, *args, **kwargs):
        """Override save to auto-generate name field"""
        self.name = self.generate_name()
        super().save(*args, **kwargs)
    
    def get_translations_text(self):
        """Get translations text from PS2 model"""
        try:
            from .models import PS2
            ps2 = PS2.objects.get(name=self.name)
            return ps2.translations if ps2.translations else ''
        except PS2.DoesNotExist:
            return ''
    
    def __str__(self):
        return self.name or f"PS {self.pk}"
    
    @staticmethod
    def parse_date_for_sorting(date_str):
        """
        Parse date string for sorting purposes using the same logic as the smart Date Range feature.
        Returns a tuple (year, is_empty) where year is the earliest year found,
        and is_empty indicates if the date field was empty.
        Empty dates should come last, so they get a very high year value.
        
        Handles complex formats like:
        - "(c. 6-5 B.C.)" -> (-6, False)
        - "(c. 1. B.C.-1 A.D.)" -> (-1, False) 
        - "6 B.C." -> (-6, False)
        - "5-4 B.C." -> (-5, False)
        - "A.D. 1" -> (1, False)
        - "A.D. 1-2" -> (1, False)
        """
        if not date_str or not date_str.strip():
            return (9999, True)  # Empty dates come last
        
        date_str = date_str.strip()
        
        # Use the same parsing logic as the smart Date Range feature
        min_val, max_val = PS._parse_date_range_for_sorting(date_str)
        
        if min_val is not None:
            return (min_val, False)
        
        # If parsing failed, try to extract any number as fallback
        numbers = re.findall(r'\d+', date_str)
        if numbers:
            earliest_year = min(int(num) for num in numbers)
            # Check if it's a BC date
            if 'B.C.' in date_str.upper() or 'BC' in date_str.upper():
                earliest_year = -earliest_year
            return (earliest_year, False)
        
        # If no numbers found, treat as empty
        return (9999, True)
    
    @staticmethod
    def _parse_date_range_for_sorting(date_str):
        """
        Parse a date string and return (min_value, max_value) for chronological comparison.
        This uses the same logic as the smart Date Range feature.
        Returns (None, None) if parsing fails.
        
        Examples:
        "(c. 6-5 B.C.)" -> (-6, -5)
        "(c. 1. B.C.-1 A.D.)" -> (-1, 1)
        "6 B.C." -> (-6, -6)
        "5-4 B.C." -> (-5, -4) 
        "A.D. 1" -> (1, 1)
        "A.D. 1-2" -> (1, 2)
        """
        if not date_str:
            return None, None
        
        # Remove parentheses and "c." prefix
        clean_date = re.sub(r'^\(c\.\s*', '', date_str)
        clean_date = re.sub(r'\)$', '', clean_date)
        clean_date = clean_date.strip()
        
        # Handle BC dates
        if 'B.C.' in clean_date:
            # Look for patterns like "6 B.C." or "5-4 B.C."
            bc_match = re.search(r'(\d+)(?:-(\d+))?\s*B\.C\.', clean_date)
            if bc_match:
                start_num = int(bc_match.group(1))
                end_num = int(bc_match.group(2)) if bc_match.group(2) else start_num
                # BC dates are negative, and higher numbers are earlier
                return (-start_num, -end_num)
        
        # Handle AD dates
        elif 'A.D.' in clean_date:
            # Look for patterns like "A.D. 1" or "A.D. 1-2"
            ad_match = re.search(r'A\.D\.\s*(\d+)(?:-(\d+))?', clean_date)
            if ad_match:
                start_num = int(ad_match.group(1))
                end_num = int(ad_match.group(2)) if ad_match.group(2) else start_num
                return (start_num, end_num)
        
        # Handle cross-era dates like "1. B.C.-1 A.D."
        cross_era_match = re.search(r'(\d+)\.?\s*B\.C\.\s*-\s*(\d+)\s*A\.D\.', clean_date)
        if cross_era_match:
            bc_num = int(cross_era_match.group(1))
            ad_num = int(cross_era_match.group(2))
            return (-bc_num, ad_num)
        
        return None, None
    
    @staticmethod
    def parse_passage_number_for_sorting(passage_str):
        """
        Parse passage number string for sorting purposes.
        Handles ranges like "15-25" by using the start number.
        Returns a float for proper numeric sorting.
        """
        if not passage_str or not passage_str.strip():
            return 0.0
        
        passage_str = passage_str.strip()
        
        # Handle ranges (e.g., "15-25", "1.5-2.0")
        if '-' in passage_str:
            parts = passage_str.split('-', 1)
            if len(parts) == 2:
                try:
                    start_num = float(parts[0].strip())
                    return start_num
                except (ValueError, TypeError):
                    pass
        
        # Handle single numbers
        try:
            return float(passage_str)
        except (ValueError, TypeError):
            # If it's not a number, try to extract the first number
            numbers = re.findall(r'\d+\.?\d*', passage_str)
            if numbers:
                return float(numbers[0])
            return 0.0
    
    @classmethod
    def get_sort_key(cls, obj):
        """
        Generate a sort key for a PS object.
        Returns a tuple for proper multi-level sorting:
        (date_year, is_date_empty, author, title, passage_level1, passage_level2, passage_level3)
        Empty dates should come at the very end.
        """
        date_year, is_date_empty = cls.parse_date_for_sorting(obj.date)
        author = obj.author or ''
        title = obj.title or ''
        passage1 = cls.parse_passage_number_for_sorting(obj.passage_level1_number)
        passage2 = cls.parse_passage_number_for_sorting(obj.passage_level2_number)
        passage3 = cls.parse_passage_number_for_sorting(obj.passage_level3_number)
        
        # Ensure empty dates come at the very end by using a very high year
        # and making the is_date_empty flag sort after non-empty dates
        if is_date_empty:
            # Empty dates get the highest possible year and True flag comes after False
            return (9999, True, author, title, passage1, passage2, passage3)
        else:
            return (date_year, False, author, title, passage1, passage2, passage3)


class PS2(models.Model):
    """PS2 model for storing large content (editions, commentaries, and translations)"""
    name = models.CharField(
        max_length=500,
        verbose_name="Name",
        blank=True,
        null=True,
        help_text="Name field for PS2 (no auto-generation)"
    )
    editions = models.TextField(
        verbose_name="Editions", 
        blank=True, 
        null=True,
        help_text="Information about editions"
    )
    commentaries = models.TextField(
        verbose_name="Commentaries", 
        blank=True, 
        null=True,
        help_text="Information about commentaries"
    )
    translations = models.TextField(
        verbose_name="Translations",
        blank=True,
        null=True,
        help_text="Information about translations"
    )
    
    class Meta:
        verbose_name = "PS Details"
        verbose_name_plural = "PS Details"
        db_table = 'core_ps2'
        ordering = ['name']
        indexes = [
            Index(fields=['name'], name='ps2_name_idx'),
        ]
    
    def __str__(self):
        return self.name or f"PS2 {self.pk}"

class Tag(models.Model):
    name = models.CharField(
        max_length=255, 
        verbose_name="Name",
        validators=[
            MinLengthValidator(1, message="Name cannot be empty"),
            MaxLengthValidator(255, message="Name cannot exceed 255 characters")
        ],
        db_index=True,  # Add database index for faster lookups
        help_text="Human-readable name for the tag"
    )
    fileable_under = models.CharField(
        max_length=255, 
        verbose_name="Fileable Under", 
        blank=True, 
        null=True,
        help_text="Parent tag or category for filing"
    )
    rgb = models.CharField(
        max_length=255, 
        verbose_name="RGB", 
        blank=True, 
        null=True,
        validators=[
            RegexValidator(
                regex=r'^#?([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$',
                message="RGB must be a valid hex color code (e.g., #FF0000 or #F00)"
            )
        ],
        help_text="RGB color code for the tag"
    )
    url = models.URLField(
        verbose_name="URL", 
        blank=True, 
        null=True,
        help_text="URL associated with the tag"
    )
    
    class Meta:
        verbose_name = "Tag"
        verbose_name_plural = "Tags"
        ordering = ['name']
        # Add database-level constraints
        constraints = [
            # Ensure name is not empty
            CheckConstraint(
                check=~Q(name=''),
                name='tag_name_not_empty'
            ),
            # Ensure RGB is valid hex color when provided
            CheckConstraint(
                check=Q(rgb='') | Q(rgb__regex=r'^#?([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$'),
                name='tag_rgb_valid'
            ),
        ]
        # Add database indexes for better performance
        indexes = [
            Index(fields=['name'], name='tag_name_idx'),
            Index(fields=['fileable_under'], name='tag_fileable_under_idx'),
        ]
    
    def __str__(self):
        return self.name
    
    

class QU(models.Model):
    name = models.CharField(
        max_length=400, 
        verbose_name="Name",
        validators=[
            MinLengthValidator(1, message="Name cannot be empty"),
            MaxLengthValidator(400, message="Name cannot exceed 400 characters")
        ],
        db_index=True,  # Add database index for faster lookups
        help_text="Question or query name"
    )
    answer = models.TextField(
        verbose_name="Answer",
        validators=[
            MinLengthValidator(1, message="Answer cannot be empty")
        ],
        help_text="Answer text with embedded tags"
    )
    
    class Meta:
        verbose_name = "QU"
        verbose_name_plural = "QU"
        ordering = ['name']
        # Add database-level constraints
        constraints = [
            # Ensure name is not empty
            CheckConstraint(
                check=~Q(name=''),
                name='qu_name_not_empty'
            ),
            # Ensure answer is not empty
            CheckConstraint(
                check=~Q(answer=''),
                name='qu_answer_not_empty'
            ),
        ]
        # Add database indexes for better performance
        indexes = [
            Index(fields=['name'], name='qu_name_idx'),
            Index(fields=['name', 'answer'], name='qu_name_answer_idx'),
        ]
    
    def __str__(self):
        return self.name

class ImportExportLog(models.Model):
    ACTION_CHOICES = [
        ('import', 'Import'),
        ('export', 'Export'),
    ]
    STATUS_CHOICES = [
        ('success', 'Success'),
        ('error', 'Error'),
    ]
    timestamp = models.DateTimeField(
        default=timezone.now,
        db_index=True
    )
    user = models.ForeignKey(
        get_user_model(), 
        null=True, 
        blank=True, 
        on_delete=models.SET_NULL,
        db_index=True
    )
    action = models.CharField(
        max_length=10, 
        choices=ACTION_CHOICES,
        validators=[
            RegexValidator(
                regex=r'^(import|export)$',
                message="Action must be either 'import' or 'export'"
            )
        ],
        db_index=True
    )
    status = models.CharField(
        max_length=10, 
        choices=STATUS_CHOICES,
        validators=[
            RegexValidator(
                regex=r'^(success|error)$',
                message="Status must be either 'success' or 'error'"
            )
        ],
        db_index=True
    )
    message = models.CharField(
        max_length=255,
        validators=[
            MinLengthValidator(1, message="Message cannot be empty"),
            MaxLengthValidator(255, message="Message cannot exceed 255 characters")
        ],
        help_text="Log message describing the operation"
    )
    details = models.TextField(
        blank=True, 
        null=True,
        help_text="Additional details about the operation"
    )

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Import/Export Log'
        verbose_name_plural = 'Import/Export Logs'
        # Add database-level constraints
        constraints = [
            # Ensure message is not empty
            CheckConstraint(
                check=~Q(message=''),
                name='importexportlog_message_not_empty'
            ),
        ]
        # Add database indexes for better performance
        indexes = [
            Index(fields=['timestamp'], name='ie_log_timestamp_idx'),
            Index(fields=['user'], name='ie_log_user_idx'),
            Index(fields=['action'], name='ie_log_action_idx'),
            Index(fields=['status'], name='ie_log_status_idx'),
            Index(fields=['timestamp', 'action'], name='ie_log_time_action_idx'),
            Index(fields=['timestamp', 'status'], name='ie_log_time_status_idx'),
        ]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M:%S}] {self.get_action_display()} {self.get_status_display()} - {self.message}"

class BatchTagLog(models.Model):
    ACTION_CHOICES = [
        ('add', 'Add'),
        ('remove', 'Remove'),
        ('skip', 'Skip'),
    ]
    timestamp = models.DateTimeField(
        default=timezone.now,
        db_index=True
    )
    user = models.ForeignKey(
        get_user_model(), 
        null=True, 
        blank=True, 
        on_delete=models.SET_NULL,
        db_index=True
    )
    action = models.CharField(
        max_length=10, 
        choices=ACTION_CHOICES,
        validators=[
            RegexValidator(
                regex=r'^(add|remove|skip)$',
                message="Action must be 'add', 'remove', or 'skip'"
            )
        ],
        db_index=True
    )
    tag_name = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        verbose_name='Tag Name',
        help_text="Name of the tag being processed"
    )
    snippet = models.TextField(
        blank=True, 
        null=True, 
        verbose_name='Snippet',
        help_text="Text snippet being tagged"
    )
    ps_name = models.CharField(
        max_length=20, 
        blank=True, 
        null=True, 
        verbose_name='PS Name',
        db_index=True,  # Add database index for faster lookups
        help_text="Name of the PS record being processed"
    )
    details = models.TextField(
        blank=True, 
        null=True,
        help_text="Additional details about the operation"
    )

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Batch Tag Log'
        verbose_name_plural = 'Batch Tag Logs'
        # Add database indexes for better performance
        indexes = [
            Index(fields=['timestamp'], name='bt_log_timestamp_idx'),
            Index(fields=['user'], name='bt_log_user_idx'),
            Index(fields=['action'], name='bt_log_action_idx'),
            Index(fields=['ps_name'], name='bt_log_ps_name_idx'),
            Index(fields=['timestamp', 'action'], name='bt_log_time_action_idx'),
            Index(fields=['timestamp', 'user'], name='bt_log_time_user_idx'),
        ]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M:%S}] {self.get_action_display()} - {self.tag_name or 'N/A'}"


class BatchTagUndoLog(models.Model):
    """Log for tracking batch operations that can be undone"""
    timestamp = models.DateTimeField(
        default=timezone.now,
        db_index=True
    )
    user = models.ForeignKey(
        get_user_model(), 
        null=True, 
        blank=True, 
        on_delete=models.SET_NULL,
        db_index=True
    )
    operation_type = models.CharField(
        max_length=10,
        choices=[
            ('add', 'Add Tags'),
            ('remove', 'Remove Tags'),
        ],
        db_index=True
    )
    original_command_log = models.ForeignKey(
        'BatchTagCommandLog',
        on_delete=models.CASCADE,
        related_name='undo_logs',
        null=True,
        blank=True
    )
    undo_data = models.JSONField(
        help_text='Data needed to undo the operation'
    )
    is_undone = models.BooleanField(
        default=False,
        db_index=True
    )
    undone_at = models.DateTimeField(
        null=True,
        blank=True
    )
    undone_by = models.ForeignKey(
        get_user_model(),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='undone_operations'
    )
    
    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Batch Tag Undo Log'
        verbose_name_plural = 'Batch Tag Undo Logs'
        indexes = [
            Index(fields=['timestamp'], name='bt_undo_timestamp_idx'),
            Index(fields=['user'], name='bt_undo_user_idx'),
            Index(fields=['operation_type'], name='bt_undo_type_idx'),
            Index(fields=['is_undone'], name='bt_undo_status_idx'),
        ]
    
    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M:%S}] {self.get_operation_type_display()} - {'Undone' if self.is_undone else 'Available'}"
    
    def can_undo(self):
        """Check if this operation can be undone"""
        return not self.is_undone and self.undo_data is not None


class BatchTagCommandLog(models.Model):
    """Log for tracking batch tagging commands that can be re-executed"""
    COMMAND_TYPE_CHOICES = [
        ('add', 'Add Tags'),
        ('remove', 'Remove Tags'),
    ]
    
    timestamp = models.DateTimeField(
        default=timezone.now,
        db_index=True
    )
    user = models.ForeignKey(
        get_user_model(), 
        null=True, 
        blank=True, 
        on_delete=models.SET_NULL,
        db_index=True
    )
    command_type = models.CharField(
        max_length=10, 
        choices=COMMAND_TYPE_CHOICES,
        validators=[
            RegexValidator(
                regex=r'^(add|remove)$',
                message="Command type must be 'add' or 'remove'"
            )
        ],
        db_index=True
    )
    
    # Command details
    tag_codes = models.JSONField(
        default=list,
        help_text='List of tag codes used in the command'
    )
    tag_names = models.JSONField(
        default=list,
        help_text='List of tag names used in the command'
    )
    snippets = models.JSONField(
        default=list,
        help_text='List of text snippets to tag (legacy)'
    )
    text_filters = models.JSONField(
        default=list,
        help_text='List of PS text filters used in the batch operation'
    )
    
    # Results
    total_ps_processed = models.IntegerField(
        default=0, 
        help_text='Total PS records processed'
    )
    total_tags_added = models.IntegerField(
        default=0, 
        help_text='Total tags added'
    )
    total_tags_removed = models.IntegerField(
        default=0, 
        help_text='Total tags removed'
    )
    total_skipped = models.IntegerField(
        default=0, 
        help_text='Total operations skipped'
    )
    
    # Additional context
    details = models.TextField(
        blank=True, 
        null=True, 
        help_text='Additional command details'
    )
    execution_time_ms = models.IntegerField(
        default=0, 
        help_text='Command execution time in milliseconds'
    )

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Batch Tag Command Log'
        verbose_name_plural = 'Batch Tag Command Logs'
        # Add database-level constraints
        constraints = [
            # Ensure non-negative counts
            CheckConstraint(
                check=Q(total_ps_processed__gte=0),
                name='batchtagcommandlog_total_ps_processed_non_negative'
            ),
            CheckConstraint(
                check=Q(total_tags_added__gte=0),
                name='batchtagcommandlog_total_tags_added_non_negative'
            ),
            CheckConstraint(
                check=Q(total_tags_removed__gte=0),
                name='batchtagcommandlog_total_tags_removed_non_negative'
            ),
            CheckConstraint(
                check=Q(total_skipped__gte=0),
                name='batchtagcommandlog_total_skipped_non_negative'
            ),
            CheckConstraint(
                check=Q(execution_time_ms__gte=0),
                name='batchtagcommandlog_execution_time_non_negative'
            ),
        ]
        # Add database indexes for better performance
        indexes = [
            Index(fields=['timestamp'], name='btc_log_timestamp_idx'),
            Index(fields=['user'], name='btc_log_user_idx'),
            Index(fields=['command_type'], name='btc_log_cmd_type_idx'),
            Index(fields=['timestamp', 'command_type'], name='btc_log_time_cmd_idx'),
            Index(fields=['timestamp', 'user'], name='btc_log_time_user_idx'),
        ]

    def __str__(self):
        tag_names_str = ', '.join(self.tag_names[:3])  # Show first 3 tag names
        if len(self.tag_names) > 3:
            tag_names_str += f' (+{len(self.tag_names) - 3} more)'
        return f"[{self.timestamp:%Y-%m-%d %H:%M:%S}] {self.get_command_type_display()} - {tag_names_str}"

    def get_snippets_preview(self):
        """Get a preview of the snippets"""
        if not self.snippets:
            return "No snippets"
        return ', '.join(self.snippets)

    def can_re_execute(self):
        """Check if this command can be re-executed"""
        # Check if all tags still exist
        from core.models import Tag
        unique_tag_codes = set(self.tag_codes)
        existing_tags = Tag.objects.filter(code__in=unique_tag_codes)
        return existing_tags.count() == len(unique_tag_codes)

    def get_missing_tags(self):
        """Get list of tags that no longer exist"""
        from core.models import Tag
        unique_tag_codes = set(self.tag_codes)
        existing_codes = set(Tag.objects.filter(code__in=unique_tag_codes).values_list('code', flat=True))
        return [code for code in unique_tag_codes if code not in existing_codes]


class UnifiedAnnotation(models.Model):
    """Unified standoff annotation system for all text-to-target relationships"""
    
    # Generic source fields replacing source_ps/source_qu/source_tag
    source_type = models.CharField(max_length=20, choices=[
        ('ps', 'PS Record'),
        ('qu', 'QU Record'),
        ('tag', 'Tag'),
    ], default='ps', help_text="Type of the source record")
    source_id = models.PositiveIntegerField(null=True, help_text="ID of the source record")
    source_name = models.CharField(max_length=500, null=True, blank=True, help_text="Name of the source record")
    
    # Target of the annotation (what the annotation points to) - simplified design
    target_type = models.CharField(max_length=20, choices=[
        ('tag', 'Tag'),
        ('ps', 'PS Record'),
        ('qu', 'QU Record'),
        ('tag_relationship', 'Tag Relationship')
    ], default='tag')
    target_id = models.PositiveIntegerField(null=True, help_text="ID of the target record")
    target_name = models.CharField(max_length=500, null=True, help_text="Name of the target record")
    
    # Annotation details
    start_offset = models.IntegerField(help_text="Character position where annotation starts")
    end_offset = models.IntegerField(help_text="Character position where annotation ends")
    snippet = models.CharField(max_length=255, help_text="The text snippet that represents this annotation")
    annotation_type = models.CharField(max_length=20, choices=[
        ('Manual', 'Manual'),
        ('Semi-Auto', 'Semi-Auto'),
        ('Auto', 'Auto')
    ], default='Manual', help_text="How the annotation was created: Manual (user interface), Semi-Auto (single batch), Auto (multi-batch)")
    confidence = models.FloatField(default=1.0, help_text="Annotation confidence score")
    language = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        db_index=True,
        help_text="Language of the source text (e.g., 'Greek', 'Latin', 'Arabic')"
    )
    
    # Morpheus disambiguation fields
    ambi_lemma = models.CharField(
        max_length=1000,
        blank=True, 
        null=True, 
        help_text="Pipe-separated list of possible lemmas for ambiguous tokens. Format: 'lemma1 | lemma2 | lemma3'"
    )
    disambiguated_lemma = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        help_text="The resolved lemma after disambiguation (manual or automatic)"
    )
    morphological_analysis = models.CharField(
        max_length=1000,
        blank=True, 
        null=True, 
        help_text="Pipe-separated morphological analysis from Morpheus. Format: 'POS: morphology1, morphology2 | POS2: morphology3'"
    )
    disambiguated_morphology = models.CharField(
        max_length=1000,
        blank=True,
        null=True,
        help_text="Disambiguated morphological analysis"
    )
    ambi_dependency = models.TextField(
        blank=True,
        null=True,
        help_text="Ambiguous dependency parse"
    )
    disambiguated_dependency = models.TextField(
        blank=True,
        null=True,
        help_text="Disambiguated dependency parse"
    )
    ambi_semantics = models.TextField(
        blank=True,
        null=True,
        help_text="Ambiguous semantic information"
    )
    disambiguated_semantics = models.TextField(
        blank=True,
        null=True,
        help_text="Disambiguated semantic information"
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True, related_name="updated_unified_annotations")
    
    class Meta:
        verbose_name = "Unified Annotation"
        verbose_name_plural = "Unified Annotations"
        ordering = ["source_type", "source_id", "start_offset"]
        indexes = [
            # Source-based indexes (generic)
            Index(fields=["source_type", "source_id", "start_offset"], name="ua_src_tid_start_idx"),
            Index(fields=["source_type", "source_name", "start_offset"], name="ua_src_tname_start_idx"),
            # Target-based indexes (simplified)
            Index(fields=["target_type", "target_id"], name="unified_ann_tgt_type_id_idx"),
            Index(fields=["target_type", "target_name"], name="unified_ann_tgt_type_name_idx"),
            # Fast path for semi-remove of tag annotations on PS: source_type=ps AND target_type=tag AND target_id
            Index(fields=["source_type", "target_type", "target_id"], name="ua_src_tgt_target_idx"),
            # Optional: speed snippet-filtered removes (case-insensitive scanning still needed at DB level)
            Index(fields=["source_type", "target_type", "target_id", "snippet"], name="ua_src_tgt_tid_snippet_idx"),
            # General indexes
            Index(fields=["annotation_type"], name="unified_ann_type_idx"),
            Index(fields=["created_at"], name="unified_ann_created_idx"),
            # Composite to speed ps-tag lookups used in hxfilter
            Index(fields=["source_type", "target_type", "source_id", "start_offset"], name="ua_src_tgt_sid_start_idx"),
            # User-based indexes for user profile queries
            Index(fields=["created_by"], name="ua_created_by_idx"),
            Index(fields=["updated_by"], name="ua_updated_by_idx"),
            Index(fields=["created_by", "created_at"], name="ua_created_by_date_idx"),
            Index(fields=["updated_by", "updated_at"], name="ua_updated_by_date_idx"),
        ]
        constraints = [
            # Ensure valid offsets
            CheckConstraint(
                check=Q(start_offset__gte=0) & Q(end_offset__gt=models.F("start_offset")),
                name="valid_unified_annotation_offsets"
            ),
            # Prevent duplicate annotations for the same source span and target
            UniqueConstraint(
                fields=[
                    "source_type", "source_id", "start_offset", "end_offset", "target_type", "target_id"
                ],
                name="ua_unique_span_target"
            ),
            # Ensure source_type present and at least one of source_id/source_name present
            CheckConstraint(
                check=Q(source_type__in=['ps','qu','tag']) & (Q(source_id__isnull=False) | Q(source_name__isnull=False)),
                name="unified_annotation_source_required"
            ),
            # Ensure target_id and target_name are set for all target types when target_type is specified
            CheckConstraint(
                check=Q(target_type__isnull=True) | (Q(target_id__isnull=False) & Q(target_name__isnull=False)),
                name="unified_annotation_target_required"
            )
        ]
    
    def get_target_object(self):
        """Get the actual target object based on type and ID"""
        if not self.target_id:
            return None
        if self.target_type == 'tag':
            return Tag.objects.get(id=self.target_id)
        elif self.target_type == 'ps':
            return PS.objects.get(id=self.target_id)
        elif self.target_type == 'qu':
            return QU.objects.get(id=self.target_id)
        return None
    
    def get_source_object(self):
        """Get the actual source object"""
        if not self.source_id or not self.source_type:
            return None
        if self.source_type == 'ps':
            return PS.objects.get(id=self.source_id)
        if self.source_type == 'qu':
            return QU.objects.get(id=self.source_id)
        if self.source_type == 'tag':
            return Tag.objects.get(id=self.source_id)
        return None

    def __str__(self):
        source_name = self.get_source_name()
        target_name = self.get_target_name()
        return f"{source_name} -> {target_name} ({self.start_offset}-{self.end_offset})"
    
    def save(self, *args, **kwargs):
        """Auto-populate source_name when ID is set; keep target_name as provided"""
        if self.source_id and not self.source_name:
            try:
                src = self.get_source_object()
                if src is not None:
                    # Most models have a name field
                    self.source_name = getattr(src, 'name', None)
            except Exception:
                pass
        super().save(*args, **kwargs)
    
    def get_source_name(self):
        """Get the name of the source record"""
        return self.source_name or "Unknown"
    
    def get_target_name(self):
        """Get the name of the target record"""
        return self.target_name or "Unknown"
    
    @property
    def snippet_text(self):
        """Get the text snippet for this annotation"""
        if self.snippet:
            return self.snippet
        
        # Fallback to extracting from source text
        try:
            src = self.get_source_object()
            if not src:
                return ""
            if self.source_type == 'ps' and getattr(src, 'content_text', None):
                return src.content_text[self.start_offset:self.end_offset]
            if self.source_type == 'qu' and getattr(src, 'answer', None):
                return src.answer[self.start_offset:self.end_offset]
            if self.source_type == 'tag' and getattr(src, 'fileable_under', None):
                return src.fileable_under[self.start_offset:self.end_offset]
        except Exception:
            return ""
        return ""

    # Backward-compat properties to ease refactor (no DB columns)
    @property
    def source_ps(self):
        if self.source_type == 'ps' and self.source_id:
            try:
                return PS.objects.get(id=self.source_id)
            except PS.DoesNotExist:
                return None
        return None

    @property
    def source_qu(self):
        if self.source_type == 'qu' and self.source_id:
            try:
                return QU.objects.get(id=self.source_id)
            except QU.DoesNotExist:
                return None
        return None

    @property
    def source_tag(self):
        if self.source_type == 'tag' and self.source_id:
            try:
                return Tag.objects.get(id=self.source_id)
            except Tag.DoesNotExist:
                return None
        return None


# Temporary aliases for backward compatibility during migration
UnifiedAnnotation = UnifiedAnnotation
QUAnnotation = UnifiedAnnotation  
TagAnnotation = UnifiedAnnotation


class ImportTemplate(models.Model):
    """Save and reuse import configurations"""
    name = models.CharField(max_length=100, help_text="Template name")
    description = models.TextField(blank=True, help_text="Template description")
    model_name = models.CharField(max_length=50, choices=[
        ('ps', 'PS (Primary Source)'),
        ('tag', 'Tag'),
        ('qu', 'QU (Questions)')
    ])
    field_mappings = models.JSONField(default=dict, help_text="Field mapping configuration")
    duplicate_strategy = models.CharField(max_length=20, choices=[
        ('skip', 'Skip duplicates'),
        ('update', 'Update duplicates'),
        ('append', 'Append to duplicates')
    ], default='skip')
    validation_rules = models.JSONField(default=dict, help_text="Custom validation rules")
    transformations = models.JSONField(default=list, help_text="Data transformations to apply")
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True, related_name="updated_import_templates")
    
    class Meta:
        verbose_name = "Import Template"
        verbose_name_plural = "Import Templates"
        ordering = ['name']
        indexes = [
            Index(fields=['model_name'], name='import_template_model_idx'),
            Index(fields=['created_by'], name='import_template_created_by_idx'),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.get_model_name_display()})"


class ImportSession(models.Model):
    """Track import sessions for analytics and recovery"""
    import_id = models.CharField(max_length=100, unique=True, db_index=True)
    template = models.ForeignKey(ImportTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    model_name = models.CharField(max_length=50)
    file_name = models.CharField(max_length=255)
    file_size = models.BigIntegerField()
    total_records = models.IntegerField()
    processed_records = models.IntegerField(default=0)
    created_records = models.IntegerField(default=0)
    updated_records = models.IntegerField(default=0)
    skipped_records = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=[
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled')
    ], default='pending')
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True)
    error_details = models.JSONField(default=list, help_text="Detailed error information")
    
    class Meta:
        verbose_name = "Import Session"
        verbose_name_plural = "Import Sessions"
        ordering = ['-started_at']
        indexes = [
            Index(fields=['import_id'], name='import_session_id_idx'),
            Index(fields=['status'], name='import_session_status_idx'),
            Index(fields=['created_by'], name='import_session_created_by_idx'),
            Index(fields=['started_at'], name='import_session_started_idx'),
        ]
    
    def __str__(self):
        return f"Import {self.import_id} - {self.get_status_display()}"
    
    @property
    def duration(self):
        """Calculate import duration"""
        if self.completed_at and self.started_at:
            return self.completed_at - self.started_at
        return None
    
    @property
    def success_rate(self):
        """Calculate success rate percentage"""
        if self.total_records > 0:
            successful = self.created_records + self.updated_records
            return round((successful / self.total_records) * 100, 2)
        return 0


class ImportLog(models.Model):
    """Store detailed import log entries for each row processed"""
    import_session = models.ForeignKey(ImportSession, on_delete=models.CASCADE, related_name='log_entries')
    row_number = models.IntegerField()
    row_name = models.CharField(max_length=255)
    action_type = models.CharField(max_length=20, choices=[
        ('skipped', 'Skipped'),
        ('processing', 'Processing'),
        ('created', 'Created'),
        ('updated', 'Updated'),
        ('error', 'Error'),
        ('exception', 'Exception')
    ])
    action_details = models.TextField(blank=True, help_text="Detailed action information")
    field_actions = models.JSONField(default=list, help_text="Field-level actions performed")
    error_message = models.TextField(blank=True, help_text="Error message if applicable")
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Import Log Entry"
        verbose_name_plural = "Import Log Entries"
        ordering = ['import_session', 'row_number']
        indexes = [
            Index(fields=['import_session', 'row_number'], name='import_log_session_row_idx'),
            Index(fields=['action_type'], name='import_log_action_type_idx'),
            Index(fields=['timestamp'], name='import_log_timestamp_idx'),
        ]
    
    def __str__(self):
        return f"{self.import_session.import_id} - Row {self.row_number}: {self.get_action_type_display()}"


class UserFavorite(models.Model):
    """User-specific favorites for both texts (author-title pairs) and tags with hybrid cache+DB storage"""
    
    FAVORITE_TYPE_CHOICES = [
        ('text', 'Text'),
        ('tag', 'Tag'),
    ]
    
    user = models.ForeignKey(
        get_user_model(),
        on_delete=models.CASCADE,
        db_index=True,
        help_text="User who owns this favorite"
    )
    favorite_type = models.CharField(
        max_length=10,
        choices=FAVORITE_TYPE_CHOICES,
        default='text',
        db_index=True,
        help_text="Type of favorite: text or tag"
    )
    
    # Text favorites fields (for author-title pairs)
    author = models.CharField(
        max_length=255,
        verbose_name="Author",
        blank=True,
        null=True,
        help_text="Author of the work (for text favorites)"
    )
    title = models.CharField(
        max_length=255,
        verbose_name="Title", 
        blank=True,
        null=True,
        help_text="Title of the work (for text favorites)"
    )
    
    # Tag favorites fields (for tag hierarchy items)
    tag_name = models.CharField(
        max_length=255,
        verbose_name="Tag Name",
        blank=True,
        null=True,
        help_text="Name of the tag (for tag favorites)"
    )
    tag_code = models.CharField(
        max_length=255,
        verbose_name="Tag Code",
        blank=True,
        null=True,
        help_text="Code of the tag (for tag favorites)"
    )
    tag_hierarchy_path = models.TextField(
        verbose_name="Tag Hierarchy Path",
        blank=True,
        null=True,
        help_text="Full hierarchy path for the tag (for tag favorites)"
    )
    
    # Common fields
    display_name = models.CharField(
        max_length=512,
        verbose_name="Display Name",
        help_text="Formatted display name for the favorite"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="When this favorite was created"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When this favorite was last updated"
    )
    
    class Meta:
        verbose_name = "User Favorite"
        verbose_name_plural = "User Favorites"
        ordering = ['user', 'favorite_type', 'display_name']
        # Ensure unique favorites per user and type
        constraints = [
            # Unique text favorites (author-title pairs)
            UniqueConstraint(
                fields=['user', 'favorite_type', 'author', 'title'],
                condition=models.Q(favorite_type='text'),
                name='unique_user_text_favorite'
            ),
            # Unique tag favorites (tag_code)
            UniqueConstraint(
                fields=['user', 'favorite_type', 'tag_code'],
                condition=models.Q(favorite_type='tag'),
                name='unique_user_tag_favorite'
            ),
        ]
        indexes = [
            Index(fields=['user'], name='user_favorite_user_idx'),
            Index(fields=['favorite_type'], name='user_favorite_type_idx'),
            Index(fields=['user', 'favorite_type'], name='user_favorite_user_type_idx'),
            Index(fields=['author'], name='user_favorite_author_idx'),
            Index(fields=['title'], name='user_favorite_title_idx'),
            Index(fields=['tag_name'], name='user_favorite_tag_name_idx'),
            Index(fields=['tag_code'], name='user_favorite_tag_code_idx'),
            Index(fields=['created_at'], name='user_favorite_created_idx'),
        ]
    
    def save(self, *args, **kwargs):
        """Auto-generate display_name when saving"""
        if not self.display_name:
            if self.favorite_type == 'text':
                self.display_name = f"{self.author} - {self.title}"
            elif self.favorite_type == 'tag':
                self.display_name = self.tag_name or self.tag_code or 'Unknown Tag'
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.user.username}: {self.display_name} ({self.get_favorite_type_display()})"
    
    @classmethod
    def get_user_favorites_list(cls, user, favorite_type=None):
        """Get user's favorites as a list of dicts (compatible with existing API)"""
        queryset = cls.objects.filter(user=user)
        if favorite_type:
            queryset = queryset.filter(favorite_type=favorite_type)
        
        favorites = queryset.order_by('favorite_type', 'display_name')
        result = []
        
        for fav in favorites:
            if fav.favorite_type == 'text':
                result.append({
                    'type': 'text',
                    'author': fav.author,
                    'title': fav.title,
                    'display': fav.display_name
                })
            elif fav.favorite_type == 'tag':
                result.append({
                    'type': 'tag',
                    'tag_name': fav.tag_name,
                    'tag_code': fav.tag_code,
                    'tag_hierarchy_path': fav.tag_hierarchy_path,
                    'display': fav.display_name
                })
        
        return result
    
    @classmethod
    def get_user_text_favorites_list(cls, user):
        """Get user's text favorites as a list of dicts (backward compatibility)"""
        return cls.get_user_favorites_list(user, favorite_type='text')
    
    @classmethod
    def get_user_tag_favorites_list(cls, user):
        """Get user's tag favorites as a list of dicts"""
        return cls.get_user_favorites_list(user, favorite_type='tag')
    
    @classmethod
    def sync_to_cache(cls, user):
        """Sync user's favorites from database to cache"""
        from django.core.cache import cache
        cache_key = f'user_favorites_{user.id}'
        favorites_list = cls.get_user_favorites_list(user)
        cache.set(cache_key, favorites_list, 86400)  # 24 hour timeout
        return favorites_list
    
    @classmethod
    def sync_from_cache(cls, user):
        """Sync user's favorites from cache to database"""
        from django.core.cache import cache
        cache_key = f'user_favorites_{user.id}'
        cached_favorites = cache.get(cache_key, [])
        
        # Clear existing favorites for this user
        cls.objects.filter(user=user).delete()
        
        # Add favorites from cache
        for fav_data in cached_favorites:
            if fav_data.get('type') == 'text':
                cls.objects.create(
                    user=user,
                    favorite_type='text',
                    author=fav_data['author'],
                    title=fav_data['title'],
                    display_name=fav_data.get('display', f"{fav_data['author']} - {fav_data['title']}")
                )
            elif fav_data.get('type') == 'tag':
                cls.objects.create(
                    user=user,
                    favorite_type='tag',
                    tag_name=fav_data.get('tag_name'),
                    tag_code=fav_data.get('tag_code'),
                    tag_hierarchy_path=fav_data.get('tag_hierarchy_path'),
                    display_name=fav_data.get('display', fav_data.get('tag_name', 'Unknown Tag'))
                )
        
        return len(cached_favorites)


class UserProfile(models.Model):
    """User profile with permissions for disambiguator and annotator access"""
    
    user = models.OneToOneField(
        get_user_model(),
        on_delete=models.CASCADE,
        related_name='profile',
        help_text='Associated user account'
    )
    can_access_disambiguator = models.BooleanField(
        default=False,
        help_text='Allow access to the Disambiguator tool'
    )
    disambiguator_languages = models.JSONField(
        default=list,
        help_text="List of languages the user can disambiguate (e.g., ['greek', 'latin', 'arabic'])"
    )
    annotator_languages = models.JSONField(
        default=list,
        help_text="List of languages the user can annotate/access in PS records (e.g., ['greek', 'latin', 'arabic'])"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'
        ordering = ['user__username']
        indexes = [
            models.Index(fields=['user'], name='user_profile_user_idx'),
            models.Index(fields=['can_access_disambiguator'], name='user_profile_disambiguator_idx'),
            models.Index(fields=['created_at'], name='user_profile_created_idx'),
            models.Index(fields=['updated_at'], name='user_profile_updated_idx'),
            models.Index(fields=['user', 'can_access_disambiguator'], name='user_profile_user_dis_idx'),
        ]
    
    def __str__(self):
        return f"{self.user.username} Profile"
    
    @classmethod
    def get_user_annotator_languages(cls, user):
        """Get the languages a user can annotate/access"""
        if user.is_superuser:
            return None  # Superusers can access all languages
        
        try:
            profile = user.profile
            return profile.annotator_languages if profile.annotator_languages else []
        except cls.DoesNotExist:
            return []
    
    @classmethod
    def get_user_disambiguator_languages(cls, user):
        """Get the languages a user can disambiguate"""
        if user.is_superuser:
            return None  # Superusers can access all languages
        
        try:
            profile = user.profile
            if not profile.can_access_disambiguator:
                return []
            return profile.disambiguator_languages if profile.disambiguator_languages else []
        except cls.DoesNotExist:
            return []

