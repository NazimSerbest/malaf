#!/usr/bin/env python3
"""
Simple runner script for Greek Forms UniqueTokens Utilities

This script makes it easy to run the Greek forms uniqueTokens utilities from the project folder.
It automatically activates the virtual environment and runs the specified command.
"""

import sys
import subprocess
import os

def main():
    # Get the directory where this script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Path to the virtual environment (one level up)
    venv_path = os.path.join(script_dir, '..', 'venv', 'bin', 'activate')
    
    # Check if virtual environment exists
    if not os.path.exists(venv_path):
        print("Error: Virtual environment not found at", venv_path)
        print("Please make sure the virtual environment is set up correctly.")
        sys.exit(1)
    
    # Get the command arguments (skip the script name)
    args = sys.argv[1:]
    
    if not args:
        print("Usage: python run_unique_tokens_utils.py <command> [options]")
        print("\nAvailable commands:")
        print("  mine [--force]           - Mine data from uniqueTokens (--force to regenerate)")
        print("  stats                    - Show database statistics")
        print("  search <lemma>           - Search for a specific lemma")
        print("  form <attested_form>     - Search for lemmas containing a form")
        print("  top [n]                  - Show top N lemmas by form count (default: 10)")
        print("  export <lemma> [file]    - Export lemma forms to CSV")
        sys.exit(1)
    
    command = args[0].lower()
    
    # Run the utility script with the provided arguments
    # Use the virtual environment's Python
    venv_python = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'venv', 'bin', 'python3')
    cmd = [venv_python, 'greek_forms_unique_tokens_utils.py'] + args
    
    # Construct the full command with virtual environment activation
    full_cmd = f"source {venv_path} && cd {script_dir} && {' '.join(cmd)}"
    
    try:
        # Run the command
        result = subprocess.run(full_cmd, shell=True, check=True)
        return result.returncode
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {e}")
        return e.returncode
    except Exception as e:
        print(f"Unexpected error: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
