from django import template
from django.utils.safestring import mark_safe

register = template.Library()

@register.simple_tag
def optimized_name_display(admin_instance, obj, annotations_map, tags_map):
    """Template tag for optimized name display"""
    return admin_instance.name_display_optimized(obj, annotations_map, tags_map)

@register.simple_tag  
def optimized_annotated_text_preview(admin_instance, obj, annotations_map):
    """Template tag for optimized annotated text preview"""
    return admin_instance.annotated_text_preview_optimized(obj, annotations_map)
