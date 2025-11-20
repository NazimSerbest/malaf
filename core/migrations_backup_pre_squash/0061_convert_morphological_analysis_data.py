# Generated manually to convert JSON morphological analysis to plain text

from django.db import migrations
import json


def convert_json_to_text(apps, schema_editor):
    """Convert JSON morphological analysis data to plain text format"""
    UnifiedAnnotation = apps.get_model('core', 'UnifiedAnnotation')
    
    # Get all annotations with morphological analysis
    annotations = UnifiedAnnotation.objects.filter(
        morphological_analysis__isnull=False
    ).exclude(morphological_analysis='')
    
    print(f"Converting {annotations.count()} annotations with morphological analysis...")
    
    converted_count = 0
    for annotation in annotations:
        try:
            # Parse the JSON data
            if isinstance(annotation.morphological_analysis, str):
                # Try to parse as JSON
                try:
                    data = json.loads(annotation.morphological_analysis)
                except (json.JSONDecodeError, TypeError):
                    # Already plain text, skip
                    continue
            else:
                # Already a Python object
                data = annotation.morphological_analysis
            
            # Convert to plain text format
            if isinstance(data, list):
                # List of analysis items
                formatted_parts = []
                for item in data:
                    if isinstance(item, dict):
                        pos = item.get('pos', '')
                        morphology = item.get('morphology', '')
                        if pos and morphology:
                            formatted_parts.append(f"{pos}: {morphology}")
                
                if formatted_parts:
                    annotation.morphological_analysis = ' | '.join(formatted_parts)
                    annotation.save(update_fields=['morphological_analysis'])
                    converted_count += 1
                    
            elif isinstance(data, dict):
                # Single analysis item
                pos = data.get('pos', '')
                morphology = data.get('morphology', '')
                if pos and morphology:
                    annotation.morphological_analysis = f"{pos}: {morphology}"
                    annotation.save(update_fields=['morphological_analysis'])
                    converted_count += 1
                    
        except Exception as e:
            print(f"Error converting annotation {annotation.id}: {e}")
            continue
    
    print(f"Converted {converted_count} annotations to plain text format")


def reverse_convert_text_to_json(apps, schema_editor):
    """Reverse conversion - convert plain text back to JSON (not recommended)"""
    # This is a one-way conversion, so we don't implement reverse
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0060_convert_morphological_analysis_to_text'),
    ]

    operations = [
        migrations.RunPython(
            convert_json_to_text,
            reverse_convert_text_to_json,
        ),
    ]
