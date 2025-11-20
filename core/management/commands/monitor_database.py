"""
Management command to monitor database health and performance.
"""

from django.core.management.base import BaseCommand
from django.conf import settings
from core.services.database_pool_service import (
    get_connection_pool, 
    get_performance_monitor,
    DatabaseHealthCheck
)
import time
import json


class Command(BaseCommand):
    help = 'Monitor database health and performance'

    def add_arguments(self, parser):
        parser.add_argument(
            '--continuous',
            action='store_true',
            help='Run monitoring continuously',
        )
        parser.add_argument(
            '--interval',
            type=int,
            default=30,
            help='Monitoring interval in seconds (default: 30)',
        )
        parser.add_argument(
            '--json',
            action='store_true',
            help='Output results in JSON format',
        )
        parser.add_argument(
            '--health-check',
            action='store_true',
            help='Perform health check only',
        )
        parser.add_argument(
            '--performance-stats',
            action='store_true',
            help='Show performance statistics only',
        )
        parser.add_argument(
            '--reset-pool',
            action='store_true',
            help='Reset the connection pool',
        )

    def handle(self, *args, **options):
        if options['reset_pool']:
            self.reset_connection_pool()
            return

        if options['health_check']:
            self.perform_health_check(options['json'])
            return

        if options['performance_stats']:
            self.show_performance_stats(options['json'])
            return

        if options['continuous']:
            self.monitor_continuously(options['interval'], options['json'])
        else:
            self.show_comprehensive_stats(options['json'])

    def reset_connection_pool(self):
        """Reset the connection pool."""
        self.stdout.write("Resetting connection pool...")
        DatabaseHealthCheck.reset_connection_pool()
        self.stdout.write(
            self.style.SUCCESS("Connection pool reset successfully")
        )

    def perform_health_check(self, json_output=False):
        """Perform a database health check."""
        health_status = DatabaseHealthCheck.check_connection_health()
        connection_stats = DatabaseHealthCheck.get_connection_stats()

        if json_output:
            result = {
                'health_status': health_status,
                'connection_stats': connection_stats,
                'timestamp': time.time()
            }
            self.stdout.write(json.dumps(result, indent=2))
        else:
            self.stdout.write("=== Database Health Check ===")
            self.stdout.write(f"Health Status: {'✓ Healthy' if health_status else '✗ Unhealthy'}")
            self.stdout.write(f"Total Connections: {connection_stats['total_connections']}")
            self.stdout.write(f"Available Connections: {connection_stats['available_connections']}")
            self.stdout.write(f"Pool Utilization: {connection_stats['pool_utilization']:.2%}")
            self.stdout.write("=" * 30)

    def show_performance_stats(self, json_output=False):
        """Show database performance statistics."""
        performance_monitor = get_performance_monitor()
        perf_stats = performance_monitor.get_performance_stats()
        conn_stats = performance_monitor.get_connection_usage_stats()

        if json_output:
            result = {
                'performance_stats': perf_stats,
                'connection_usage_stats': conn_stats,
                'timestamp': time.time()
            }
            self.stdout.write(json.dumps(result, indent=2))
        else:
            self.stdout.write("=== Database Performance Statistics ===")
            self.stdout.write(f"Average Query Time: {perf_stats['avg_query_time']:.3f}s")
            self.stdout.write(f"Max Query Time: {perf_stats['max_query_time']:.3f}s")
            self.stdout.write(f"Min Query Time: {perf_stats['min_query_time']:.3f}s")
            self.stdout.write(f"Total Queries: {perf_stats['total_queries']}")
            
            if conn_stats:
                self.stdout.write(f"Average Pool Utilization: {conn_stats['avg_utilization']:.2%}")
                self.stdout.write(f"Max Pool Utilization: {conn_stats['max_utilization']:.2%}")
                self.stdout.write(f"Min Pool Utilization: {conn_stats['min_utilization']:.2%}")
            
            self.stdout.write("=" * 40)

    def show_comprehensive_stats(self, json_output=False):
        """Show comprehensive database statistics."""
        # Health check
        health_status = DatabaseHealthCheck.check_connection_health()
        connection_stats = DatabaseHealthCheck.get_connection_stats()
        
        # Performance stats
        performance_monitor = get_performance_monitor()
        perf_stats = performance_monitor.get_performance_stats()
        conn_usage_stats = performance_monitor.get_connection_usage_stats()

        if json_output:
            result = {
                'health_check': {
                    'status': health_status,
                    'connection_stats': connection_stats
                },
                'performance': {
                    'query_stats': perf_stats,
                    'connection_usage': conn_usage_stats
                },
                'timestamp': time.time()
            }
            self.stdout.write(json.dumps(result, indent=2))
        else:
            self.stdout.write("=== Database Monitoring Report ===")
            self.stdout.write(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}")
            self.stdout.write("")
            
            # Health section
            self.stdout.write("HEALTH STATUS:")
            self.stdout.write(f"  Database Health: {'✓ Healthy' if health_status else '✗ Unhealthy'}")
            self.stdout.write(f"  Total Connections: {connection_stats['total_connections']}")
            self.stdout.write(f"  Available Connections: {connection_stats['available_connections']}")
            self.stdout.write(f"  Pool Utilization: {connection_stats['pool_utilization']:.2%}")
            self.stdout.write("")
            
            # Performance section
            self.stdout.write("PERFORMANCE STATISTICS:")
            self.stdout.write(f"  Average Query Time: {perf_stats['avg_query_time']:.3f}s")
            self.stdout.write(f"  Max Query Time: {perf_stats['max_query_time']:.3f}s")
            self.stdout.write(f"  Min Query Time: {perf_stats['min_query_time']:.3f}s")
            self.stdout.write(f"  Total Queries: {perf_stats['total_queries']}")
            
            if conn_usage_stats:
                self.stdout.write("")
                self.stdout.write("CONNECTION USAGE:")
                self.stdout.write(f"  Average Pool Utilization: {conn_usage_stats['avg_utilization']:.2%}")
                self.stdout.write(f"  Max Pool Utilization: {conn_usage_stats['max_utilization']:.2%}")
                self.stdout.write(f"  Min Pool Utilization: {conn_usage_stats['min_utilization']:.2%}")
                self.stdout.write(f"  Usage Records: {conn_usage_stats['total_records']}")
            
            self.stdout.write("=" * 40)

    def monitor_continuously(self, interval, json_output=False):
        """Monitor database continuously."""
        self.stdout.write(f"Starting continuous monitoring (interval: {interval}s)")
        self.stdout.write("Press Ctrl+C to stop")
        
        try:
            while True:
                self.show_comprehensive_stats(json_output)
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write("\nMonitoring stopped by user")
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Monitoring error: {e}")
            )
