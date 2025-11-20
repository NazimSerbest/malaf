#!/bin/bash
# Malaf Server Management Script
# Usage: ./manage_servers.sh [list|stop|cleanup]

ACTION=${1:-list}

case $ACTION in
    list)
        echo "Checking for running Malaf servers..."
        echo

        # Check common ports
        for port in 8000 8002 8003; do
            pid_file="logs/django_${port}.pid"
            if [ -f "$pid_file" ]; then
                pid=$(cat "$pid_file")
                if kill -0 $pid 2>/dev/null; then
                    echo "✓ Server running on port $port (PID: $pid)"
                else
                    echo "✗ Stale PID file for port $port (PID: $pid) - process not running"
                fi
            else
                echo "○ No server on port $port"
            fi
        done
        ;;

    stop)
        echo "Stopping all Malaf servers..."
        echo

        # Stop servers on common ports
        for port in 8000 8002 8003; do
            pid_file="logs/django_${port}.pid"
            if [ -f "$pid_file" ]; then
                pid=$(cat "$pid_file")
                if kill -0 $pid 2>/dev/null; then
                    echo "Stopping server on port $port (PID: $pid)..."
                    kill $pid
                    # Wait a moment for graceful shutdown
                    sleep 2
                    if kill -0 $pid 2>/dev/null; then
                        echo "Force killing server on port $port..."
                        kill -9 $pid
                    fi
                    rm -f "$pid_file"
                    echo "✓ Server on port $port stopped"
                else
                    echo "Removing stale PID file for port $port..."
                    rm -f "$pid_file"
                fi
            fi
        done
        ;;

    cleanup)
        echo "Cleaning up stale PID files..."
        echo

        for port in 8000 8002 8003; do
            pid_file="logs/django_${port}.pid"
            if [ -f "$pid_file" ]; then
                pid=$(cat "$pid_file")
                if ! kill -0 $pid 2>/dev/null; then
                    echo "Removing stale PID file for port $port (PID: $pid)"
                    rm -f "$pid_file"
                fi
            fi
        done
        echo "✓ Cleanup completed"
        ;;

    *)
        echo "Usage: $0 [list|stop|cleanup]"
        echo
        echo "Commands:"
        echo "  list     - List all running servers and check PID files"
        echo "  stop     - Stop all running servers"
        echo "  cleanup  - Remove stale PID files for dead processes"
        exit 1
        ;;
esac




