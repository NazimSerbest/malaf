"""
Mixin class for CSV export functionality.
Extracted from admin.py to eliminate code duplication.
"""
import csv
import io
from django.http import HttpResponse
from django.contrib import messages
from django.utils.encoding import smart_str


class ExportMixin:
    """Mixin class providing CSV export functionality for admin classes."""
    
    def export_selected_to_csv(self, request, queryset):
        """
        Export selected records to CSV format.
        
        Args:
            request: HTTP request object
            queryset: QuerySet of selected records
            
        Returns:
            HttpResponse with CSV file
        """
        if not queryset.exists():
            messages.warning(request, "No records selected for export.")
            return None
        
        # Get the model's export fields
        export_fields = self.get_export_fields()
        
        # Create CSV response
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{self.get_export_filename()}.csv"'
        
        # Write CSV content
        writer = csv.writer(response)
        
        # Write header row
        writer.writerow([smart_str(field_label) for field_label in export_fields.values()])
        
        # Write data rows
        for obj in queryset:
            row = self.get_export_field_values(obj)
            writer.writerow([smart_str(value) for value in row])
        
        messages.success(request, f"Successfully exported {queryset.count()} records to CSV.")
        return response
    
    def get_export_fields(self):
        """
        Get the fields to export. Override in subclasses to customize.
        
        Returns:
            Dictionary mapping field names to display labels
        """
        # Default implementation - export all fields
        return {field.name: field.verbose_name for field in self.model._meta.fields}
    
    def get_export_field_values(self, obj):
        """
        Get the field values for export. Override in subclasses to customize.
        
        Args:
            obj: Model instance
            
        Returns:
            List of field values in the same order as get_export_fields()
        """
        field_values = []
        for field_name in self.get_export_fields().keys():
            field_values.append(self.get_field_value(obj, field_name))
        return field_values
    
    def get_export_filename(self):
        """
        Get the filename for the export. Override in subclasses to customize.
        
        Returns:
            String filename (without extension)
        """
        return f"{self.model._meta.verbose_name_plural}_export"
    
    def get_field_value(self, obj, field_name):
        """
        Get the value of a field for export. Override in subclasses to customize.
        
        Args:
            obj: Model instance
            field_name: Name of the field
            
        Returns:
            Field value
        """
        try:
            field = self.model._meta.get_field(field_name)
            value = getattr(obj, field_name)
            
            # Handle special field types
            if hasattr(field, 'choices') and field.choices:
                # For choice fields, get the display value
                return dict(field.choices).get(value, value)
            elif hasattr(value, 'all'):  # Many-to-many field
                return ', '.join(str(item) for item in value.all())
            else:
                return value
        except Exception:
            return getattr(obj, field_name, '')
    
    def export_all_to_csv(self, request):
        """
        Export all records to CSV format.
        
        Args:
            request: HTTP request object
            
        Returns:
            HttpResponse with CSV file
        """
        queryset = self.get_queryset(request)
        return self.export_selected_to_csv(request, queryset)
