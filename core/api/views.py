"""
API Views for Malaf models
"""
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q
from django.shortcuts import get_object_or_404

from core.models import PS, Tag, QU
from core.api.serializers import (
    PSSerializer, PSSearchSerializer, TagSerializer, TagHierarchySerializer,
    QUSerializer, QUSearchSerializer, BatchTagSerializer, ImportExportSerializer,
    HealthCheckSerializer, RateLimitSerializer
)
from core.services.batch_tag_service import BatchTagService
from core.services.import_export_service import ImportExportService
from core.services.monitoring_service import MonitoringService
from core.decorators import rate_limit, api_key_required

# Initialize service instances
batch_tag_service = BatchTagService()
import_export_service = ImportExportService()
monitoring_service = MonitoringService()


class PSViewSet(viewsets.ModelViewSet):
    """ViewSet for PS (Passages) model"""
    queryset = PS.objects.all()
    serializer_class = PSSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'content_text']
    ordering_fields = ['name', 'id']
    ordering = ['name']
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=200)
    def search(self, request):
        """Search PS records by name or content"""
        query = request.query_params.get('q', '')
        if not query:
            return Response({'error': 'Query parameter "q" is required'}, status=400)
        
        queryset = self.queryset.filter(
            Q(name__icontains=query) | Q(content_text__icontains=query)
        )[:50]  # Limit results
        
        serializer = PSSearchSerializer(queryset, many=True)
        return Response({
            'results': serializer.data,
            'count': queryset.count(),
            'query': query
        })
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=100)
    def statistics(self, request):
        """Get PS statistics"""
        total_count = PS.objects.count()
        with_editions = PS.objects.filter(editions__isnull=False).exclude(editions='').count()
        with_translations = PS.objects.filter(translations__isnull=False).exclude(translations='').count()
        with_commentaries = PS.objects.filter(commentaries__isnull=False).exclude(commentaries='').count()
        
        return Response({
            'total_count': total_count,
            'with_editions': with_editions,
            'with_translations': with_translations,
            'with_commentaries': with_commentaries,
            'with_editions_percent': round((with_editions / total_count * 100), 2) if total_count > 0 else 0,
            'with_translations_percent': round((with_translations / total_count * 100), 2) if total_count > 0 else 0,
            'with_commentaries_percent': round((with_commentaries / total_count * 100), 2) if total_count > 0 else 0,
        })


class TagViewSet(viewsets.ModelViewSet):
    """ViewSet for Tag model"""
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['fileable_under', 'rgb']
    search_fields = ['code', 'name']
    ordering_fields = ['code', 'name', 'fileable_under']
    ordering = ['code']
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=100)
    def hierarchy(self, request):
        """Get tag hierarchy for visualization"""
        queryset = self.queryset
        serializer = TagHierarchySerializer(queryset, many=True)
        return Response({
            'tags': serializer.data,
            'total_tags': queryset.count()
        })
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=50)
    def categories(self, request):
        """Get unique categories (fileable_under)"""
        categories = Tag.objects.values_list('fileable_under', flat=True).distinct()
        return Response({
            'categories': list(categories)
        })
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=50)
    def colors(self, request):
        """Get unique colors (rgb)"""
        colors = Tag.objects.values_list('rgb', flat=True).distinct()
        return Response({
            'colors': list(colors)
        })


class QUViewSet(viewsets.ModelViewSet):
    """ViewSet for QU (Questions) model"""
    queryset = QU.objects.all()
    serializer_class = QUSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'answer']
    ordering_fields = ['name', 'id']
    ordering = ['name']
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=200)
    def search(self, request):
        """Search QU records by question or answer"""
        query = request.query_params.get('q', '')
        if not query:
            return Response({'error': 'Query parameter "q" is required'}, status=400)
        
        queryset = self.queryset.filter(
            Q(name__icontains=query) | Q(answer__icontains=query)
        )[:50]  # Limit results
        
        serializer = QUSearchSerializer(queryset, many=True)
        return Response({
            'results': serializer.data,
            'count': queryset.count(),
            'query': query
        })


class BatchTagViewSet(viewsets.ViewSet):
    """ViewSet for batch tagging operations"""
    permission_classes = [IsAdminUser]
    
    @action(detail=False, methods=['post'])
    @rate_limit(requests_per_hour=10)
    def preview(self, request):
        """Preview batch tagging operation"""
        serializer = BatchTagSerializer(data=request.data)
        if serializer.is_valid():
            result = batch_tag_service.preview_batch_tag(
                model_name='ps',  # Default to PS model
                search_criteria={'snippets': [serializer.validated_data['search_criteria']]},
                tag_code=serializer.validated_data['tag_code']
            )
            return Response(result)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'])
    @rate_limit(requests_per_hour=5)
    def apply(self, request):
        """Apply batch tagging operation"""
        serializer = BatchTagSerializer(data=request.data)
        if serializer.is_valid():
            result = batch_tag_service.apply_batch_tag(
                model_name='ps',  # Default to PS model
                search_criteria={'snippets': [serializer.validated_data['search_criteria']]},
                tag_code=serializer.validated_data['tag_code']
            )
            return Response(result)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ImportExportViewSet(viewsets.ViewSet):
    """ViewSet for import/export operations"""
    permission_classes = [IsAdminUser]
    
    @action(detail=False, methods=['post'])
    @rate_limit(requests_per_hour=5)
    def export(self, request):
        """Export data to CSV"""
        serializer = ImportExportSerializer(data=request.data)
        if serializer.is_valid():
            result = import_export_service.export_data(
                model_name=serializer.validated_data['model_name'],
                columns=serializer.validated_data.get('columns'),
                include_hyperlinks=serializer.validated_data.get('include_hyperlinks', True)
            )
            return Response(result)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'])
    @rate_limit(requests_per_hour=2)
    def import_data(self, request):
        """Import data from CSV"""
        # This would handle file upload and import
        return Response({'message': 'Import functionality requires file upload'}, status=status.HTTP_501_NOT_IMPLEMENTED)


class HealthCheckViewSet(viewsets.ViewSet):
    """ViewSet for health check endpoints"""
    permission_classes = []  # No authentication required for health checks
    
    @action(detail=False, methods=['get'])
    def basic(self, request):
        """Basic health check"""
        health_status = monitoring_service.get_system_health()
        serializer = HealthCheckSerializer(data=health_status)
        serializer.is_valid()
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=60)
    def detailed(self, request):
        """Detailed health check with metrics"""
        metrics = monitoring_service.collect_all_metrics()
        health_status = monitoring_service.get_system_health()
        
        return Response({
            'status': health_status['status'],
            'metrics': metrics,
            'issues': health_status.get('issues', [])
        })
    
    @action(detail=False, methods=['get'])
    @rate_limit(requests_per_hour=30)
    def cache(self, request):
        """Cache health check"""
        from core.services.cache_service import CacheService
        cache_service = CacheService()
        cache_stats = cache_service.get_cache_stats()
        return Response(cache_stats)
