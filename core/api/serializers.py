"""
API Serializers for Malaf models
"""
from rest_framework import serializers
from core.models import PS, Tag, QU


class PSSerializer(serializers.ModelSerializer):
    """Serializer for PS (Passages) model"""
    
    class Meta:
        model = PS
        fields = ['id', 'name', 'content_text', 'editions', 'translations', 'commentaries']
        read_only_fields = ['id']


class PSSearchSerializer(serializers.ModelSerializer):
    """Serializer for PS search results"""
    
    class Meta:
        model = PS
        fields = ['id', 'name', 'content_text']


class TagSerializer(serializers.ModelSerializer):
    """Serializer for Tag model"""
    
    class Meta:
        model = Tag
        fields = ['code', 'name', 'fileable_under', 'rgb', 'url']
        read_only_fields = ['code']


class TagHierarchySerializer(serializers.ModelSerializer):
    """Serializer for Tag hierarchy visualization"""
    children_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Tag
        fields = ['code', 'name', 'fileable_under', 'rgb', 'url', 'children_count']
    
    def get_children_count(self, obj):
        """Get count of child tags"""
        return Tag.objects.filter(fileable_under=obj.name).count()


class QUSerializer(serializers.ModelSerializer):
    """Serializer for QU (Questions) model"""
    
    class Meta:
        model = QU
        fields = ['id', 'name', 'answer']
        read_only_fields = ['id']


class QUSearchSerializer(serializers.ModelSerializer):
    """Serializer for QU search results"""
    
    class Meta:
        model = QU
        fields = ['id', 'name', 'answer']


class BatchTagSerializer(serializers.Serializer):
    """Serializer for batch tagging operations"""
    search_criteria = serializers.CharField(help_text="Search criteria for batch tagging")
    tag_code = serializers.CharField(help_text="Tag code to apply")
    preview_only = serializers.BooleanField(default=True, help_text="Preview only, don't apply changes")
    
    def validate_tag_code(self, value):
        """Validate that the tag code exists"""
        if not Tag.objects.filter(code=value).exists():
            raise serializers.ValidationError(f"Tag with code '{value}' does not exist")
        return value


class ImportExportSerializer(serializers.Serializer):
    """Serializer for import/export operations"""
    model_name = serializers.ChoiceField(
        choices=[('ps', 'PS'), ('tag', 'Tag'), ('qu', 'QU')],
        help_text="Model to import/export"
    )
    columns = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        help_text="Specific columns to include"
    )
    include_hyperlinks = serializers.BooleanField(
        default=True,
        help_text="Include hyperlinks in export"
    )


class HealthCheckSerializer(serializers.Serializer):
    """Serializer for health check responses"""
    status = serializers.CharField(help_text="System status")
    timestamp = serializers.FloatField(help_text="Unix timestamp")
    service = serializers.CharField(help_text="Service name")
    version = serializers.CharField(help_text="Service version")
    issues = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        help_text="List of issues if any"
    )


class RateLimitSerializer(serializers.Serializer):
    """Serializer for rate limit information"""
    limit = serializers.IntegerField(help_text="Rate limit")
    remaining = serializers.IntegerField(help_text="Remaining requests")
    reset_time = serializers.DateTimeField(help_text="When the rate limit resets")
    window = serializers.IntegerField(help_text="Rate limit window in seconds")
