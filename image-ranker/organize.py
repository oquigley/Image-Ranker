#!/usr/bin/env python3
"""
Organize Ranked Images

This script moves images into folders based on their accumulated votes.
Run this after you've done enough voting sessions to rank your images.

Folders created:
  rank_5_best/    - 80%+ thumbs up
  rank_4_good/    - 60-80% thumbs up  
  rank_3_neutral/ - 40-60% thumbs up
  rank_2_poor/    - 20-40% thumbs up
  rank_1_worst/   - <20% thumbs up
  unranked/       - Not enough votes yet
"""

import os
import json
import shutil
from pathlib import Path
from collections import defaultdict

# Configuration - match these to your app.py settings
CONFIG = {
    "images_folder": "./images",
    "votes_file": "./votes.json",
    "output_folder": "./ranked",
    "min_votes": 3,  # Minimum votes needed to be ranked
    "supported_extensions": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff"}
}

RANK_FOLDERS = {
    5: "rank_5_best",
    4: "rank_4_good",
    3: "rank_3_neutral",
    2: "rank_2_poor",
    1: "rank_1_worst",
    None: "unranked"
}


def calculate_rank(up: int, down: int) -> int | None:
    """Calculate rank based on vote ratio."""
    total = up + down
    
    if total < CONFIG["min_votes"]:
        return None
    
    ratio = up / total
    
    if ratio >= 0.8:
        return 5
    elif ratio >= 0.6:
        return 4
    elif ratio >= 0.4:
        return 3
    elif ratio >= 0.2:
        return 2
    else:
        return 1


def load_votes() -> dict:
    """Load vote data from JSON file."""
    votes_path = Path(CONFIG["votes_file"])
    if votes_path.exists():
        with open(votes_path, "r") as f:
            return json.load(f)
    return {}


def get_image_files() -> list[str]:
    """Get all supported image files from the images folder."""
    images_path = Path(CONFIG["images_folder"])
    if not images_path.exists():
        return []
    
    files = []
    for ext in CONFIG["supported_extensions"]:
        files.extend(images_path.glob(f"*{ext}"))
        files.extend(images_path.glob(f"*{ext.upper()}"))
    
    return [f.name for f in files if f.is_file()]


def organize_images(dry_run: bool = False, copy_mode: bool = False):
    """
    Organize images into ranked folders.
    
    Args:
        dry_run: If True, only show what would happen without moving files
        copy_mode: If True, copy files instead of moving them
    """
    votes = load_votes()
    images = get_image_files()
    
    if not images:
        print(f"No images found in {CONFIG['images_folder']}")
        return
    
    # Create output directories
    output_path = Path(CONFIG["output_folder"])
    if not dry_run:
        for folder in RANK_FOLDERS.values():
            (output_path / folder).mkdir(parents=True, exist_ok=True)
    
    # Organize images by rank
    rank_counts = defaultdict(int)
    operations = []
    
    for img in images:
        vote_data = votes.get(img, {"up": 0, "down": 0})
        up = vote_data.get("up", 0)
        down = vote_data.get("down", 0)
        total = up + down
        
        rank = calculate_rank(up, down)
        folder = RANK_FOLDERS[rank]
        
        src = Path(CONFIG["images_folder"]) / img
        dst = output_path / folder / img
        
        operations.append({
            "filename": img,
            "rank": rank,
            "folder": folder,
            "up": up,
            "down": down,
            "total": total,
            "src": src,
            "dst": dst
        })
        
        rank_counts[rank] += 1
    
    # Print summary
    print("\n" + "=" * 60)
    print("IMAGE RANKING SUMMARY")
    print("=" * 60)
    print(f"\nTotal images: {len(images)}")
    print(f"Minimum votes required: {CONFIG['min_votes']}")
    print(f"\nRank distribution:")
    
    for rank in [5, 4, 3, 2, 1, None]:
        folder = RANK_FOLDERS[rank]
        count = rank_counts[rank]
        label = f"★{rank}" if rank else "Unranked"
        bar = "█" * min(count, 40)
        print(f"  {label:10} │ {count:4} │ {bar}")
    
    print(f"\nOutput folder: {output_path.absolute()}")
    print(f"Mode: {'COPY' if copy_mode else 'MOVE'}")
    
    if dry_run:
        print("\n[DRY RUN - No files will be modified]")
        print("\nSample operations:")
        for op in operations[:10]:
            action = "COPY" if copy_mode else "MOVE"
            print(f"  {action}: {op['filename']}")
            print(f"         → {op['folder']}/ (↑{op['up']} ↓{op['down']})")
        if len(operations) > 10:
            print(f"  ... and {len(operations) - 10} more")
    else:
        print("\nProcessing...")
        
        for i, op in enumerate(operations):
            if copy_mode:
                shutil.copy2(op["src"], op["dst"])
            else:
                shutil.move(op["src"], op["dst"])
            
            # Progress indicator
            if (i + 1) % 50 == 0 or i == len(operations) - 1:
                print(f"  Processed {i + 1}/{len(operations)} images")
        
        print("\n✓ Done!")
        print(f"\nImages organized into: {output_path.absolute()}")
    
    print()


def show_detailed_rankings():
    """Show detailed rankings for all images."""
    votes = load_votes()
    images = get_image_files()
    
    if not images:
        print(f"No images found in {CONFIG['images_folder']}")
        return
    
    # Build rankings
    rankings = []
    for img in images:
        vote_data = votes.get(img, {"up": 0, "down": 0})
        up = vote_data.get("up", 0)
        down = vote_data.get("down", 0)
        total = up + down
        ratio = up / total if total > 0 else 0.5
        rank = calculate_rank(up, down)
        
        rankings.append({
            "filename": img,
            "up": up,
            "down": down,
            "total": total,
            "ratio": ratio,
            "rank": rank
        })
    
    # Sort by ratio
    rankings.sort(key=lambda x: (-x["ratio"], -x["total"]))
    
    print("\n" + "=" * 80)
    print("DETAILED IMAGE RANKINGS")
    print("=" * 80)
    print(f"\n{'Rank':<6} {'Score':<8} {'Votes':<12} {'Filename'}")
    print("-" * 80)
    
    for item in rankings:
        rank_str = f"★{item['rank']}" if item['rank'] else "---"
        score_str = f"{item['ratio']*100:.0f}%"
        votes_str = f"↑{item['up']} ↓{item['down']}"
        print(f"{rank_str:<6} {score_str:<8} {votes_str:<12} {item['filename'][:50]}")
    
    print()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Organize images into ranked folders based on voting data.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python organize.py --dry-run     Show what would happen without moving files
  python organize.py               Move images into ranked folders
  python organize.py --copy        Copy instead of move
  python organize.py --list        Show detailed rankings without organizing
  python organize.py --min-votes 5 Require at least 5 votes to be ranked
        """
    )
    
    parser.add_argument(
        "--dry-run", "-n",
        action="store_true",
        help="Show what would happen without actually moving files"
    )
    parser.add_argument(
        "--copy", "-c",
        action="store_true",
        help="Copy files instead of moving them"
    )
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="Show detailed rankings without organizing"
    )
    parser.add_argument(
        "--min-votes", "-m",
        type=int,
        default=3,
        help="Minimum votes required for an image to be ranked (default: 3)"
    )
    parser.add_argument(
        "--images", "-i",
        type=str,
        default="./images",
        help="Path to images folder (default: ./images)"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="./ranked",
        help="Path to output folder (default: ./ranked)"
    )
    
    args = parser.parse_args()
    
    # Update config with CLI args
    CONFIG["min_votes"] = args.min_votes
    CONFIG["images_folder"] = args.images
    CONFIG["output_folder"] = args.output
    
    if args.list:
        show_detailed_rankings()
    else:
        organize_images(dry_run=args.dry_run, copy_mode=args.copy)
