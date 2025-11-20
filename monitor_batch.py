#!/usr/bin/env python
import sys
import time
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.core.cache import cache

def monitor_operation(operation_id):
    print(f"\n{'='*80}")
    print(f"MONITORING BATCH OPERATION: {operation_id}")
    print(f"{'='*80}\n")
    
    last_current = 0
    start_time = time.time()
    last_update = time.time()
    no_data_count = 0
    
    while True:
        try:
            # Get progress
            progress = cache.get(f'batch_progress_{operation_id}')
            
            if not progress:
                no_data_count += 1
                if no_data_count > 20:  # 10 seconds without data
                    print("\n\nOperation ended or no progress data available")
                    break
                time.sleep(0.5)
                continue
            
            no_data_count = 0
            last_update = time.time()
            current = progress.get('current', 0)
            total = progress.get('total', 0)
            percentage = progress.get('percentage', 0)
            status = progress.get('status', 'unknown')
            message = progress.get('message', '')
            
            # Calculate rate
            elapsed = time.time() - start_time
            if elapsed > 0 and current > 0:
                rate = current / elapsed
                eta = (total - current) / rate if rate > 0 and total > current else 0
                print(f"\r[{percentage:3d}%] {current}/{total} | {status:12s} | Rate: {rate:5.1f}/s | ETA: {eta:4.0f}s | {message[:35]:<35}", end='', flush=True)
            else:
                print(f"\r[{percentage:3d}%] {current}/{total} | {status:12s} | {message[:50]:<50}", end='', flush=True)
            
            last_current = current
            
            if status in ['completed', 'error', 'cancelled']:
                print(f"\n\n{'='*80}")
                print(f"Operation {status.upper()}!")
                print(f"Total time: {elapsed:.1f} seconds")
                if status == 'completed' and total > 0:
                    print(f"Average rate: {total/elapsed:.1f} items/second")
                    print(f"Total processed: {current} items")
                if status == 'error':
                    print(f"Error message: {message}")
                print(f"{'='*80}\n")
                break
            
            time.sleep(0.5)
            
        except KeyboardInterrupt:
            print("\n\nMonitoring stopped by user")
            break
        except Exception as e:
            print(f"\nError during monitoring: {e}")
            time.sleep(1)

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python monitor_batch.py <operation_id>")
        sys.exit(1)
    
    operation_id = sys.argv[1]
    monitor_operation(operation_id)

