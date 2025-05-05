import argparse
import csv
from typing import Dict, List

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

def compare_csv_results(file1: str, file2: str) -> None:
    """Compare two CSV result files and print detailed differences"""
    
    # Read both files using existing read_csv function
    data1 = read_csv(file1)
    data2 = read_csv(file2)

    # Create dictionaries with filename as key
    dict1 = {item['filename']: item for item in data1}
    dict2 = {item['filename']: item for item in data2}

    # Find common and unique files
    common_files = set(dict1.keys()).intersection(dict2.keys())
    only_in_file1 = set(dict1.keys()) - common_files
    only_in_file2 = set(dict2.keys()) - common_files

    # Initialize total differences
    total_exits_diff = 0
    total_entries_diff = 0

    # Compare common files
    discrepancies = []
    for filename in sorted(common_files):
        res1 = dict1[filename]
        res2 = dict2[filename]
        
        diff = {
            'filename': filename,
            'differences': []
        }

        exits_diff = abs(res1['exits'] - res2['exits'])
        entries_diff = abs(res1['entries'] - res2['entries'])

        if exits_diff > 0:
            diff['differences'].append(f"exits ({res1['exits']} vs {res2['exits']})")
            total_exits_diff += exits_diff
        if entries_diff > 0:
            diff['differences'].append(f"entries ({res1['entries']} vs {res2['entries']})")
            total_entries_diff += entries_diff
        if res1['moving'] != res2['moving']:
            diff['differences'].append(f"moving ({res1['moving']} vs {res2['moving']})")

        if diff['differences']:
            discrepancies.append(diff)

    # Print report
    print(f"\nComparison Report:")
    print(f"Total files in {file1}: {len(data1)}")
    print(f"Total files in {file2}: {len(data2)}")
    print(f"\nFiles only in {file1}: {len(only_in_file1)}")
    print(f"Files only in {file2}: {len(only_in_file2)}")
    print(f"Common files: {len(common_files)}")
    print(f"Files with discrepancies: {len(discrepancies)}\n")

    # Print detailed discrepancies
    if discrepancies:
        print("Detailed differences:")
        for diff in discrepancies[:10]:  # Show first 10 discrepancies
            print(f"\nFile: {diff['filename']}")
            for d in diff['differences']:
                print(f"  - {d}")
        
        if len(discrepancies) > 10:
            print(f"\n... and {len(discrepancies)-10} more differences")

    # Print unique files if any
    if only_in_file1:
        print(f"\nFiles only in {file1}:")
        for f in sorted(only_in_file1)[:5]:
            print(f"  - {f}")
        if len(only_in_file1) > 5:
            print(f"  ... and {len(only_in_file1)-5} more")

    if only_in_file2:
        print(f"\nFiles only in {file2}:")
        for f in sorted(only_in_file2)[:5]:
            print(f"  - {f}")
        if len(only_in_file2) > 5:
            print(f"  ... and {len(only_in_file2)-5} more")

    # Print total absolute differences
    print("\nTotal absolute differences:")
    print(f"Exits: {total_exits_diff}")
    print(f"Entries: {total_entries_diff}")
    print(f"Combined total: {total_exits_diff + total_entries_diff}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Compare two CSV result files')
    parser.add_argument('file1', type=str, help='First CSV file')
    parser.add_argument('file2', type=str, help='Second CSV file')
    args = parser.parse_args()

    compare_csv_results(args.file1, args.file2)
