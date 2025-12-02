#!/usr/bin/env python3
"""
Image Comparison Ranker - Rank images by comparing triplets.
Pick your favorite from 3 images, Elo-style scoring determines overall ranking.
Uses Swiss-style pairing for efficiency.
"""

import os
import json
import random
import shutil
import math
from pathlib import Path
from flask import Flask, render_template, jsonify, request, send_from_directory

app = Flask(__name__)

# Configuration
CONFIG = {
    "images_folder": "./images",
    "scores_file": "./scores.json",
    "min_comparisons": 5,  # Minimum comparisons per image before considered "ranked"
    "k_factor": 32,  # Elo K-factor (higher = faster rating changes)
    "starting_elo": 1000,
    "supported_extensions": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff"}
}

# History for undo (stores last 50 actions)
action_history = []
MAX_HISTORY = 50


def load_scores():
    """Load score data from JSON file."""
    if os.path.exists(CONFIG["scores_file"]):
        with open(CONFIG["scores_file"], "r") as f:
            return json.load(f)
    return {}


def save_scores(scores):
    """Save score data to JSON file."""
    with open(CONFIG["scores_file"], "w") as f:
        json.dump(scores, f, indent=2)


def get_image_files():
    """Get all supported image files from the images folder."""
    images_path = Path(CONFIG["images_folder"])
    if not images_path.exists():
        return []
    
    files = set()  # Use set to avoid duplicates on case-insensitive filesystems
    for ext in CONFIG["supported_extensions"]:
        for f in images_path.glob(f"*{ext}"):
            if f.is_file():
                files.add(f.name)
        for f in images_path.glob(f"*{ext.upper()}"):
            if f.is_file():
                files.add(f.name)
    
    return list(files)


def get_or_create_score(scores, filename):
    """Get existing score or create new entry."""
    if filename not in scores:
        scores[filename] = {
            "elo": CONFIG["starting_elo"],
            "comparisons": 0,
            "wins": 0,
            "losses": 0
        }
    return scores[filename]


def expected_score(rating_a, rating_b):
    """Calculate expected score (probability of A winning) using Elo formula."""
    return 1 / (1 + math.pow(10, (rating_b - rating_a) / 400))


def update_elo(winner_elo, loser_elo, k=None):
    """
    Update Elo ratings after a match.
    Returns (new_winner_elo, new_loser_elo)
    """
    if k is None:
        k = CONFIG["k_factor"]
    
    expected_win = expected_score(winner_elo, loser_elo)
    expected_lose = expected_score(loser_elo, winner_elo)
    
    new_winner = winner_elo + k * (1 - expected_win)
    new_loser = loser_elo + k * (0 - expected_lose)
    
    return new_winner, new_loser


def select_triplet(images, scores):
    """
    Select 3 images for comparison using Swiss-style pairing.
    Prioritizes images with fewer comparisons and similar ratings.
    """
    # Deduplicate images list just in case
    images = list(set(images))
    
    # Filter out rejected images
    images = [img for img in images if not scores.get(img, {}).get("rejected", False)]
    
    if len(images) < 3:
        return None
    
    # Build list with scores and comparison counts
    image_data = []
    for img in images:
        data = scores.get(img, {"elo": CONFIG["starting_elo"], "comparisons": 0})
        image_data.append({
            "filename": img,
            "elo": data.get("elo", CONFIG["starting_elo"]),
            "comparisons": data.get("comparisons", 0)
        })
    
    # Sort by comparisons (prioritize under-compared), with randomness to break ties
    image_data.sort(key=lambda x: (x["comparisons"], random.random()))
    
    # Take the least-compared image as anchor
    anchor = image_data[0]
    
    # Get remaining images (guaranteed different from anchor since they're at different indices)
    remaining = image_data[1:]
    
    # Sort remaining by Elo distance from anchor (Swiss-style: match similar ratings)
    remaining.sort(key=lambda x: abs(x["elo"] - anchor["elo"]) + random.uniform(0, 50))
    
    # Pick two closest in rating
    match1 = remaining[0]
    match2 = remaining[1]
    
    triplet = [anchor, match1, match2]
    random.shuffle(triplet)  # Randomize display order
    
    return triplet


@app.route("/")
def index():
    """Serve the main page."""
    return render_template("compare.html")


@app.route("/api/triplet")
def get_triplet():
    """Get 3 images to compare."""
    images = get_image_files()
    
    if len(images) < 3:
        return jsonify({"error": f"Need at least 3 images, found {len(images)}"}), 400
    
    scores = load_scores()
    triplet = select_triplet(images, scores)
    
    if not triplet:
        # Count how many are rejected vs total
        rejected_count = sum(1 for img in images if scores.get(img, {}).get("rejected", False))
        active_count = len(images) - rejected_count
        if active_count < 3:
            return jsonify({"done": True, "message": f"All done! Only {active_count} images remain (rejected {rejected_count})"})
        return jsonify({"error": "Could not select images"}), 500
    
    # Debug: verify uniqueness
    filenames = [t["filename"] for t in triplet]
    if len(set(filenames)) != 3:
        print(f"WARNING: Duplicate in triplet! {filenames}")
        # Force unique selection as fallback
        unique_images = list(set(images))
        random.shuffle(unique_images)
        triplet = [
            {"filename": img, "elo": CONFIG["starting_elo"], "comparisons": 0}
            for img in unique_images[:3]
        ]
    
    # Check if all images are sufficiently compared
    min_comps = CONFIG["min_comparisons"]
    active_images = [img for img in images if not scores.get(img, {}).get("rejected", False)]
    all_ranked = all(
        scores.get(img, {}).get("comparisons", 0) >= min_comps 
        for img in active_images
    )
    
    return jsonify({
        "images": [
            {
                "filename": t["filename"],
                "url": f"/images/{t['filename']}",
                "flip": random.choice([True, False])
            }
            for t in triplet
        ],
        "all_ranked": all_ranked
    })


@app.route("/api/compare", methods=["POST"])
def compare():
    """Record comparison result. Winner vs two losers."""
    global action_history
    
    data = request.json
    winner = data.get("winner")
    losers = data.get("losers", [])
    triplet = data.get("triplet", [])  # Full triplet for undo
    
    if not winner or len(losers) != 2:
        return jsonify({"error": "Invalid comparison data"}), 400
    
    scores = load_scores()
    
    # Save state before changes for undo
    all_images = [winner] + losers
    previous_state = {}
    for img in all_images:
        if img in scores:
            previous_state[img] = dict(scores[img])
        else:
            previous_state[img] = None
    
    # Get or create entries
    winner_data = get_or_create_score(scores, winner)
    loser1_data = get_or_create_score(scores, losers[0])
    loser2_data = get_or_create_score(scores, losers[1])
    
    # Update Elo for winner vs each loser
    new_winner_elo = winner_data["elo"]
    
    for loser in losers:
        loser_data = scores[loser]
        new_winner, new_loser = update_elo(new_winner_elo, loser_data["elo"])
        new_winner_elo = new_winner
        loser_data["elo"] = new_loser
        loser_data["comparisons"] += 1
        loser_data["losses"] += 1
    
    winner_data["elo"] = new_winner_elo
    winner_data["comparisons"] += 1
    winner_data["wins"] += 1
    
    save_scores(scores)
    
    # Record action for undo
    action_history.append({
        "type": "compare",
        "triplet": triplet,
        "winner": winner,
        "losers": losers,
        "previous_state": previous_state
    })
    if len(action_history) > MAX_HISTORY:
        action_history.pop(0)
    
    return jsonify({"success": True})


@app.route("/api/reject", methods=["POST"])
def reject():
    """Reject an image - remove from comparisons and give lowest rank."""
    global action_history
    
    data = request.json
    filename = data.get("filename")
    others = data.get("others", [])  # The other images in the triplet
    triplet = data.get("triplet", [])  # Full triplet for undo
    
    if not filename:
        return jsonify({"error": "No filename provided"}), 400
    
    scores = load_scores()
    
    # Save state before changes for undo
    all_images = [filename] + others
    previous_state = {}
    for img in all_images:
        if img in scores:
            previous_state[img] = dict(scores[img])
        else:
            previous_state[img] = None
    
    # Mark as rejected with floor Elo
    if filename not in scores:
        scores[filename] = {
            "elo": 0,
            "comparisons": 0,
            "wins": 0,
            "losses": 0
        }
    
    scores[filename]["rejected"] = True
    scores[filename]["elo"] = 0  # Floor rating
    scores[filename]["comparisons"] += 1
    scores[filename]["losses"] += 1
    
    # Give slight boost to the other images (they beat a rejected one)
    for other in others:
        if other in scores:
            scores[other]["comparisons"] += 1
            scores[other]["wins"] += 1
            # Small Elo boost
            scores[other]["elo"] = scores[other].get("elo", CONFIG["starting_elo"]) + 5
    
    save_scores(scores)
    
    # Record action for undo
    action_history.append({
        "type": "reject",
        "triplet": triplet,
        "rejected": filename,
        "others": others,
        "previous_state": previous_state
    })
    if len(action_history) > MAX_HISTORY:
        action_history.pop(0)
    
    return jsonify({"success": True})


@app.route("/api/undo", methods=["POST"])
def undo():
    """Undo the last action and return that triplet."""
    global action_history
    
    if not action_history:
        return jsonify({"error": "No actions to undo"}), 400
    
    last_action = action_history.pop()
    scores = load_scores()
    
    # Restore previous state for all affected images
    for img, prev in last_action["previous_state"].items():
        if prev is None:
            # Image didn't exist before, remove it
            if img in scores:
                del scores[img]
        else:
            scores[img] = prev
    
    save_scores(scores)
    
    # Return the triplet to re-evaluate
    triplet = last_action.get("triplet", [])
    
    return jsonify({
        "success": True,
        "action_type": last_action["type"],
        "triplet": triplet
    })


@app.route("/api/stats")
def stats():
    """Get ranking statistics."""
    scores = load_scores()
    images = get_image_files()
    
    min_comps = CONFIG["min_comparisons"]
    
    # Count rejected images
    rejected_images = sum(1 for img in images if scores.get(img, {}).get("rejected", False))
    
    # Active images (not rejected)
    active_images = [img for img in images if not scores.get(img, {}).get("rejected", False)]
    active_count = len(active_images)
    
    # How many active images still need more comparisons?
    images_needing_comps = sum(
        1 for img in active_images 
        if scores.get(img, {}).get("comparisons", 0) < min_comps
    )
    
    # Count comparisons only among active images
    active_comparisons = sum(
        scores.get(img, {}).get("comparisons", 0) 
        for img in active_images
    )
    
    # Total comparisons needed: each active image needs min_comps
    total_comps_needed = active_count * min_comps
    
    return jsonify({
        "total_images": len(images),
        "active_images": active_count,
        "rejected_images": rejected_images,
        "images_needing_comps": images_needing_comps,
        "active_comparisons": active_comparisons,
        "total_comps_needed": total_comps_needed,
        "min_comparisons": min_comps
    })


@app.route("/api/rankings")
def rankings():
    """Get full rankings sorted by Elo."""
    scores = load_scores()
    images = get_image_files()
    
    rankings = []
    for img in images:
        data = scores.get(img, {"elo": CONFIG["starting_elo"], "comparisons": 0, "wins": 0, "losses": 0})
        rankings.append({
            "filename": img,
            "elo": round(data.get("elo", CONFIG["starting_elo"])),
            "comparisons": data.get("comparisons", 0),
            "wins": data.get("wins", 0),
            "losses": data.get("losses", 0),
            "rejected": data.get("rejected", False)
        })
    
    # Sort by Elo (highest first), rejected at bottom
    rankings.sort(key=lambda x: (x["rejected"], -x["elo"]))
    
    # Add rank numbers
    for i, r in enumerate(rankings):
        r["rank"] = i + 1
    
    return jsonify(rankings)


@app.route("/api/reset", methods=["POST"])
def reset():
    """Reset all scores to start fresh."""
    global action_history
    save_scores({})
    action_history = []
    return jsonify({"success": True})


@app.route("/api/config", methods=["GET"])
def get_config():
    """Get current configuration."""
    return jsonify({
        "images_folder": os.path.abspath(CONFIG["images_folder"])
    })


@app.route("/api/config", methods=["POST"])
def set_config():
    """Update configuration."""
    data = request.json or {}
    
    if "images_folder" in data:
        folder = data["images_folder"]
        if not os.path.isdir(folder):
            return jsonify({"error": f"Folder not found: {folder}"}), 400
        CONFIG["images_folder"] = folder
        return jsonify({
            "success": True,
            "images_folder": os.path.abspath(folder)
        })
    
    return jsonify({"error": "No valid config provided"}), 400


@app.route("/api/browse", methods=["POST"])
def browse_folder():
    """List subdirectories of a folder for navigation."""
    data = request.json or {}
    path = data.get("path", os.path.expanduser("~"))
    
    if path == "~":
        path = os.path.expanduser("~")
    
    path = os.path.abspath(path)
    
    if not os.path.isdir(path):
        path = os.path.dirname(path)
        if not os.path.isdir(path):
            path = os.path.expanduser("~")
    
    try:
        entries = []
        parent = os.path.dirname(path)
        if parent != path:
            entries.append({"name": "..", "path": parent, "type": "parent"})
        
        for name in sorted(os.listdir(path)):
            full_path = os.path.join(path, name)
            if os.path.isdir(full_path) and not name.startswith('.'):
                entries.append({
                    "name": name,
                    "path": full_path,
                    "type": "folder"
                })
        
        # Count images
        image_count = len(get_image_files_in(path))
        
        return jsonify({
            "current": path,
            "entries": entries,
            "image_count": image_count
        })
        
    except PermissionError:
        return jsonify({"error": "Permission denied", "current": path, "entries": []}), 403


def get_image_files_in(folder):
    """Get image files in a specific folder."""
    images_path = Path(folder)
    if not images_path.exists():
        return []
    
    files = set()
    for ext in CONFIG["supported_extensions"]:
        for f in images_path.glob(f"*{ext}"):
            if f.is_file():
                files.add(f.name)
        for f in images_path.glob(f"*{ext.upper()}"):
            if f.is_file():
                files.add(f.name)
    
    return list(files)


@app.route("/api/organize", methods=["POST"])
def organize():
    """Organize images into ranked folders based on Elo percentiles."""
    data = request.json or {}
    copy_mode = data.get("copy", False)
    output_folder = "./ranked"
    
    scores = load_scores()
    images = get_image_files()
    
    if not images:
        return jsonify({"error": "No images found"}), 404
    
    # Separate rejected and active images
    rejected = []
    active = []
    for img in images:
        img_data = scores.get(img, {})
        if img_data.get("rejected", False):
            rejected.append(img)
        else:
            elo = img_data.get("elo", CONFIG["starting_elo"])
            active.append((img, elo))
    
    # Sort active by Elo (highest first)
    active.sort(key=lambda x: -x[1])
    
    rank_folders = {
        5: "rank_5_best",
        4: "rank_4_good",
        3: "rank_3_neutral",
        2: "rank_2_poor",
        1: "rank_1_worst"
    }
    
    # Create output directories
    output_path = Path(output_folder)
    for folder in rank_folders.values():
        (output_path / folder).mkdir(parents=True, exist_ok=True)
    
    results = {folder: 0 for folder in rank_folders.values()}
    
    # Organize active images by percentile
    n = len(active)
    for i, (img, elo) in enumerate(active):
        # Determine rank by percentile position
        if n > 0:
            percentile = i / n
        else:
            percentile = 1.0
            
        if percentile < 0.2:
            rank = 5
        elif percentile < 0.4:
            rank = 4
        elif percentile < 0.6:
            rank = 3
        elif percentile < 0.8:
            rank = 2
        else:
            rank = 1
        
        folder = rank_folders[rank]
        src = Path(CONFIG["images_folder"]) / img
        dst = output_path / folder / img
        
        try:
            if copy_mode:
                shutil.copy2(src, dst)
            else:
                shutil.move(src, dst)
            results[folder] += 1
        except Exception as e:
            return jsonify({"error": f"Failed to process {img}: {str(e)}"}), 500
    
    # All rejected images go to rank_1_worst
    for img in rejected:
        folder = rank_folders[1]
        src = Path(CONFIG["images_folder"]) / img
        dst = output_path / folder / img
        
        try:
            if copy_mode:
                shutil.copy2(src, dst)
            else:
                shutil.move(src, dst)
            results[folder] += 1
        except Exception as e:
            return jsonify({"error": f"Failed to process {img}: {str(e)}"}), 500
    
    return jsonify({
        "success": True,
        "mode": "copy" if copy_mode else "move",
        "output_folder": str(output_path.absolute()),
        "results": results,
        "rejected_count": len(rejected)
    })


@app.route("/images/<path:filename>")
def serve_image(filename):
    """Serve an image file."""
    return send_from_directory(CONFIG["images_folder"], filename)


if __name__ == "__main__":
    os.makedirs(CONFIG["images_folder"], exist_ok=True)
    
    print(f"\n🖼️  Image Comparison Ranker")
    print(f"   Images folder: {os.path.abspath(CONFIG['images_folder'])}")
    print(f"   Scores file: {os.path.abspath(CONFIG['scores_file'])}")
    print(f"\n   Open http://localhost:5000 in your browser")
    print(f"   Press 1/2/3 or click to pick favorite\n")
    
    app.run(debug=True, port=5000)
