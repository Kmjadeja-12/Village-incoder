import csv
import os
from datetime import datetime

class FailedLogger:
    """Logs failed geocoding attempts to a CSV file."""
    
    def __init__(self, filename="failed_villages.csv"):
        self.filename = filename
        self.fieldnames = ["timestamp", "village_id", "query", "error"]
        
        # Create file with headers if it doesn't exist
        if not os.path.exists(self.filename):
            with open(self.filename, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=self.fieldnames)
                writer.writeheader()
                
    def log_failure(self, village_id, query: str, error: str):
        """Appends a failure record to the CSV log."""
        with open(self.filename, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=self.fieldnames)
            writer.writerow({
                "timestamp": datetime.now().isoformat(),
                "village_id": str(village_id),
                "query": query,
                "error": error
            })

    def get_all_failed_ids(self) -> set:
        """Reads the CSV and returns a set of all village IDs that have already failed."""
        failed = set()
        if not os.path.exists(self.filename):
            return failed
            
        with open(self.filename, mode='r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if "village_id" in row:
                    failed.add(str(row["village_id"]))
        return failed
