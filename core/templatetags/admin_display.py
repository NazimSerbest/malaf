from django import template

register = template.Library()

def call_admin_method(admin, method_name, obj):
    method = getattr(admin, method_name, None)
    if callable(method):
        return method(obj)
    return ''

@register.simple_tag
def admin_display(admin, method_name, obj):
    return call_admin_method(admin, method_name, obj) 