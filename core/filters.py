import django_filters
from .models import PS, Tag, QU


class PSFilter(django_filters.FilterSet):
    name = django_filters.CharFilter(lookup_expr='icontains', label='Name')
    content_text = django_filters.CharFilter(lookup_expr='icontains', label='Tagged Text')
    
    class Meta:
        model = PS
        fields = ['name', 'content_text']


class TagFilter(django_filters.FilterSet):
    code = django_filters.CharFilter(lookup_expr='icontains', label='Object ID')
    name = django_filters.CharFilter(lookup_expr='icontains', label='Name')
    rgb = django_filters.CharFilter(lookup_expr='exact', label='RGB Color')
    
    class Meta:
        model = Tag
        fields = ['code', 'name', 'rgb']


class QUFilter(django_filters.FilterSet):
    name = django_filters.CharFilter(lookup_expr='icontains', label='Name')
    answer = django_filters.CharFilter(lookup_expr='icontains', label='Answer')
    
    class Meta:
        model = QU
        fields = ['name', 'answer'] 