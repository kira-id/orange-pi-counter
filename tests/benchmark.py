import argparse
import csv
import os
from pathlib import Path
import random
from typing import List, Dict

import cv2
from orangepicounter.counter.counting import run

def write_csv(data: List[Dict], target_path: str) -> None:
    """Write dictionary data to CSV file with proper type handling"""
    with open(target_path, 'w', newline='') as csvfile:
        fieldnames = ['filename', 'exits', 'entries', 'moving']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        writer.writeheader()
        for row in data:
            # Convert boolean to string for CSV storage
            converted_row = row.copy()
            converted_row['moving'] = str(converted_row['moving'])
            writer.writerow(converted_row)

def read_csv(target_path: str) -> List[Dict]:
    """Read CSV file and convert back to original data types"""
    data = []
    with open(target_path, 'r', newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            # Convert types back from strings
            converted = {
                'filename': row['filename'],
                'exits': int(row['exits']),
                'entries': int(row['entries']),
                'moving': row['moving'].lower() == 'true'
            }
            data.append(converted)
    return data

def mock_analyze_file(filepath: str) -> Dict:
    """Mock function analyzing files and returning dictionary"""
    print("Analyzing file:", filepath)
    cap = cv2.VideoCapture(filepath)
    data = run(cap, "testcamera123")

    return {
        'filename': filepath,
        'exits': data.get('exits', -1),
        'entries': data.get('entries', -1),
        'moving': data.get('moving', False)
    }

def process_files(parent_dir: str, file_extensions: List[str]) -> List[Dict]:
    """Process all files in directory tree with given extensions"""
    collected_data = []
    
    for root, _, files in os.walk(parent_dir):
        for filename in files:
            if any(filename.endswith(ext) for ext in file_extensions):
                file_path = os.path.join(root, filename)
                collected_data.append(mock_analyze_file(str(Path(file_path).absolute())))
    
    # Sort collected data by 'filename' key
    collected_data = sorted(collected_data, key=lambda x: x["filename"])

    return collected_data

def main():
    parser = argparse.ArgumentParser(description='Process directory and store results in CSV')
    parser.add_argument('--parent_dir', type=str, required=True, 
                       help='Parent directory to search')
    parser.add_argument('--target_path', type=str, required=True,
                       help='Path to output CSV file')
    parser.add_argument('--file_extensions', type=str, nargs='+', default=['.mp4'],
                       help='File extensions to process')
    
    args = parser.parse_args()
    
    # Process files and collect data
    data = process_files(args.parent_dir, args.file_extensions)
    
    # Save data to CSV
    write_csv(data, args.target_path)
    print(f"Successfully processed {len(data)} files and saved to {args.target_path}")
    
    # Example of reading back the data
    test_read = read_csv(args.target_path)
    print("\nFirst 3 entries from CSV:")
    for entry in test_read[:3]:
        print(entry)

if __name__ == '__main__':
    main()
