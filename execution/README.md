# Execution Scripts (Layer 3)

This folder contains deterministic Python scripts that do the actual work.

## Purpose

Execution scripts handle:
- API calls
- Data processing
- File operations
- Database interactions

## Design Principles

1. **Deterministic** - Same input = same output
2. **Testable** - Can be run independently
3. **Fast** - Optimized for performance
4. **Reliable** - Proper error handling

## Script Template

```python
#!/usr/bin/env python3
"""
Script: script_name.py
Purpose: Brief description

Usage:
    python script_name.py --arg1 value1 --arg2 value2
"""

import argparse
import os
from dotenv import load_dotenv

load_dotenv()


def main(arg1: str, arg2: str) -> dict:
    """Main function that does the work."""
    # Your logic here
    result = {}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Script description")
    parser.add_argument("--arg1", required=True, help="Description")
    parser.add_argument("--arg2", required=True, help="Description")
    args = parser.parse_args()

    result = main(args.arg1, args.arg2)
    print(result)
```

## Current Scripts

Add your execution scripts here as `.py` files.
