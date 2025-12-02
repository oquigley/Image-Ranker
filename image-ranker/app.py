#!/usr/bin/env python3
"""
Image Ranker - A web-based tool for ranking images through repeated voting.
Vote with arrow keys, images accumulate scores over multiple sessions.
"""

import os
import json
import random
import shutil
from pathlib import Path
from flask import Flask, render_template, jsonify, request, send_from_directory

app = Flask(__name__)

# Configuration
CONFIG = {
    "images_folder": "./images",  # Change this to your images folder
    "votes_file": "./votes.json",
    "min_votes": 3,  # Votes needed per image to determine rank
    "supported_extensions": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff"}
}

# Vote history for undo (stores last N votes)
vote_history = []


def load_votes():
    """Load vote data from JSON file."""
    if os.path.exists(CONFIG["votes_file"]):
        with open(CONFIG["votes_file"], "r") as f:
            return json.load(f)
    return {}


def save_votes(votes):
    """Save vote data to JSON file."""
    with open(CONFIG["votes_file"], "w") as f:
        json.dump(votes, f, indent=2)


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


def calculate_rank(votes_data):
    """
    Calculate rank based on vote ratio.
    Returns a value from 1-5 based on the percentage of thumbs up.
    """
    up = votes_data.get("up", 0)
    down = votes_data.get("down", 0)
    total = up + down
    
    if total == 0:
        return None  # Not enough votes
    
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


@app.route("/")
def index():
    """Serve the main page."""
    return render_template("index.html")


@app.route("/api/random-image")
def random_image():
    """Get a random image to vote on."""
    images = get_image_files()
    
    if not images:
        return jsonify({"error": "No images found in folder", "folder": CONFIG["images_folder"]}), 404
    
    votes = load_votes()
    min_votes_for_rank = CONFIG["min_votes"]
    
    # Filter to only unranked images (fewer than min_votes)
    unranked_images = []
    for img in images:
        vote_data = votes.get(img, {"up": 0, "down": 0})
        total_votes = vote_data.get("up", 0) + vote_data.get("down", 0)
        if total_votes < min_votes_for_rank:
            unranked_images.append((img, total_votes))
    
    if not unranked_images:
        return jsonify({"done": True, "message": "All images have been ranked!"})
    
    # Calculate weights - images with fewer votes get higher weight
    weights = [1.0 / (total + 1) for img, total in unranked_images]
    
    selected = random.choices([img for img, _ in unranked_images], weights=weights, k=1)[0]
    
    # Random horizontal flip
    flip = random.choice([True, False])
    
    return jsonify({
        "filename": selected,
        "url": f"/images/{selected}",
        "flip": flip
    })


@app.route("/api/vote", methods=["POST"])
def vote():
    """Record a vote for an image."""
    data = request.json
    filename = data.get("filename")
    vote_type = data.get("vote")  # "up" or "down"
    
    if not filename or vote_type not in ["up", "down"]:
        return jsonify({"error": "Invalid vote data"}), 400
    
    votes = load_votes()
    
    if filename not in votes:
        votes[filename] = {"up": 0, "down": 0}
    
    votes[filename][vote_type] += 1
    save_votes(votes)
    
    # Save to history for undo (keep last 50)
    vote_history.append({"filename": filename, "vote": vote_type})
    if len(vote_history) > 50:
        vote_history.pop(0)
    
    return jsonify({"success": True})


@app.route("/api/undo", methods=["POST"])
def undo():
    """Undo the last vote and return that image."""
    if not vote_history:
        return jsonify({"error": "No votes to undo"}), 400
    
    last_vote = vote_history.pop()
    filename = last_vote["filename"]
    vote_type = last_vote["vote"]
    
    votes = load_votes()
    
    if filename in votes and votes[filename].get(vote_type, 0) > 0:
        votes[filename][vote_type] -= 1
        save_votes(votes)
    
    # Return the image to re-vote
    flip = random.choice([True, False])
    
    return jsonify({
        "filename": filename,
        "url": f"/images/{filename}",
        "flip": flip,
        "undone_vote": vote_type
    })


@app.route("/api/reset", methods=["POST"])
def reset():
    """Reset all votes to start fresh."""
    global vote_history
    
    # Clear votes file
    save_votes({})
    
    # Clear history
    vote_history = []
    
    return jsonify({"success": True})


@app.route("/api/stats")
def stats():
    """Get voting statistics."""
    votes = load_votes()
    images = get_image_files()
    
    total_votes = sum(v.get("up", 0) + v.get("down", 0) for v in votes.values())
    voted_images = len([img for img in images if img in votes])
    
    # Calculate rank distribution (use string keys for JSON compatibility)
    rank_counts = {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0, "unranked": 0}
    min_votes_for_rank = CONFIG["min_votes"]
    
    # Count votes toward completion
    votes_cast = 0
    for img in images:
        if img in votes:
            vote_data = votes[img]
            total = vote_data.get("up", 0) + vote_data.get("down", 0)
            votes_cast += min(total, min_votes_for_rank)  # Cap at min_votes_for_rank per image
            if total >= min_votes_for_rank:
                rank = calculate_rank(vote_data)
                if rank:
                    rank_counts[str(rank)] += 1
                else:
                    rank_counts["unranked"] += 1
            else:
                rank_counts["unranked"] += 1
        else:
            rank_counts["unranked"] += 1
    
    votes_needed = len(images) * min_votes_for_rank
    
    return jsonify({
        "total_images": len(images),
        "voted_images": voted_images,
        "total_votes": total_votes,
        "votes_cast": votes_cast,
        "votes_needed": votes_needed,
        "rank_distribution": rank_counts
    })


@app.route("/api/rankings")
def rankings():
    """Get full rankings data for all images."""
    votes = load_votes()
    images = get_image_files()
    min_votes_for_rank = CONFIG["min_votes"]
    
    rankings = []
    for img in images:
        vote_data = votes.get(img, {"up": 0, "down": 0})
        up = vote_data.get("up", 0)
        down = vote_data.get("down", 0)
        total = up + down
        
        rankings.append({
            "filename": img,
            "up": up,
            "down": down,
            "total": total,
            "ratio": up / total if total > 0 else 0.5,
            "rank": calculate_rank(vote_data) if total >= min_votes_for_rank else None
        })
    
    # Sort by ratio (best first)
    rankings.sort(key=lambda x: (-x["ratio"], -x["total"]))
    
    return jsonify(rankings)


@app.route("/api/organize", methods=["POST"])
def organize():
    """Organize images into ranked folders."""
    data = request.json or {}
    copy_mode = data.get("copy", False)
    min_votes = data.get("min_votes", CONFIG["min_votes"])
    output_folder = "./ranked"
    
    votes = load_votes()
    images = get_image_files()
    
    if not images:
        return jsonify({"error": "No images found"}), 404
    
    # Rank folders
    rank_folders = {
        5: "rank_5_best",
        4: "rank_4_good",
        3: "rank_3_neutral",
        2: "rank_2_poor",
        1: "rank_1_worst",
        None: "unranked"
    }
    
    # Create output directories
    output_path = Path(output_folder)
    for folder in rank_folders.values():
        (output_path / folder).mkdir(parents=True, exist_ok=True)
    
    # Organize images
    results = {folder: 0 for folder in rank_folders.values()}
    
    for img in images:
        vote_data = votes.get(img, {"up": 0, "down": 0})
        up = vote_data.get("up", 0)
        down = vote_data.get("down", 0)
        total = up + down
        
        # Calculate rank
        if total >= min_votes:
            ratio = up / total
            if ratio >= 0.8:
                rank = 5
            elif ratio >= 0.6:
                rank = 4
            elif ratio >= 0.4:
                rank = 3
            elif ratio >= 0.2:
                rank = 2
            else:
                rank = 1
        else:
            rank = None
        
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
    
    return jsonify({
        "success": True,
        "mode": "copy" if copy_mode else "move",
        "output_folder": str(output_path.absolute()),
        "results": results
    })


@app.route("/images/<path:filename>")
def serve_image(filename):
    """Serve an image file."""
    return send_from_directory(CONFIG["images_folder"], filename)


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
        
        # Validate folder exists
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
    
    # Handle special paths
    if path == "~":
        path = os.path.expanduser("~")
    
    path = os.path.abspath(path)
    
    if not os.path.isdir(path):
        # Try parent
        path = os.path.dirname(path)
        if not os.path.isdir(path):
            path = os.path.expanduser("~")
    
    try:
        entries = []
        
        # Add parent directory option
        parent = os.path.dirname(path)
        if parent != path:  # Not at root
            entries.append({"name": "..", "path": parent, "type": "parent"})
        
        # List subdirectories
        for name in sorted(os.listdir(path)):
            full_path = os.path.join(path, name)
            if os.path.isdir(full_path) and not name.startswith('.'):
                entries.append({
                    "name": name,
                    "path": full_path,
                    "type": "folder"
                })
        
        # Count images in current folder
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


if __name__ == "__main__":
    # Create images folder if it doesn't exist
    os.makedirs(CONFIG["images_folder"], exist_ok=True)
    
    print(f"\n🖼️  Image Ranker")
    print(f"   Images folder: {os.path.abspath(CONFIG['images_folder'])}")
    print(f"   Votes file: {os.path.abspath(CONFIG['votes_file'])}")
    print(f"\n   Open http://localhost:5000 in your browser")
    print(f"   Use ↑/↓ arrow keys to vote\n")
    
    app.run(debug=True, port=5000)
