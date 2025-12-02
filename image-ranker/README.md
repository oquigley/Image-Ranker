# Image Comparison Ranker

A fast, keyboard-driven web app for ranking large image collections using Elo-rated triplet comparisons.

## The Problem

You have hundreds or thousands of images and need to find the best ones. Comparing them one-by-one is tedious. Rating them 1-5 stars is inconsistent. You need a better way.

## The Solution

This tool shows you 3 images at a time. Pick your favorite. An Elo rating system (like chess rankings) handles the math, surfacing your best images to the top with surprisingly few comparisons.

**Key features:**
- **Triplet comparisons** — Easier than absolute ratings; just pick the best of three
- **Elo scoring** — Images that beat strong images rise faster
- **Swiss-style pairing** — Efficiently matches similar-ranked images to refine rankings quickly
- **Rejection culling** — Quickly eliminate obvious losers to reduce total comparisons needed
- **Undo support** — Fix mistakes with one keypress
- **Keyboard-driven** — 1/2/3 to pick, Q/W/E to reject, ← to undo
- **Automatic organization** — Sort images into ranked folders when done

## Use Cases

- Curating AI-generated images (Stable Diffusion, Midjourney, ComfyUI, etc.)
- Selecting best photos from a shoot
- Ranking reference images for art projects
- Sorting any large image collection by subjective quality

## How It Works

1. Point it at a folder of images
2. Compare triplets until the ranking stabilizes
3. Click "Organize" to sort images into ranked folders

For N images, you'll need roughly N×2 comparisons to get a reliable ranking — far fewer than comparing every possible pair.

## Keyboard Controls

| Key | Action |
|-----|--------|
| **1 / 2 / 3** | Pick favorite image |
| **Q / W / E** | Reject image 1 / 2 / 3 |
| **←** | Undo last action |
| **Esc** | Close panels |

## Also Included

`app.py` — A simpler thumbs-up/thumbs-down ranker for quick sorting into quality tiers rather than precise rankings.

---

## Installation Guide (Beginners)

This is a Python application that runs locally on your computer. It opens in your web browser but everything stays on your machine — no images are uploaded anywhere.

### What You'll Need

- **Python** — A programming language. You may already have it if you use ComfyUI or other AI tools.
- **Flask** — A small add-on that lets Python show web pages. You'll install this with one command.

### Step-by-Step Setup

#### 1. Check if you have Python

Open a terminal:
- **Windows:** Press `Win+R`, type `cmd`, press Enter
- **Mac:** Open Spotlight (`Cmd+Space`), type `Terminal`, press Enter

Type this and press Enter:
```
python --version
```

If you see something like `Python 3.10.6`, you're good! Skip to step 3.

If you see an error, you need to install Python:

#### 2. Install Python (if needed)

**Windows:**
1. Go to [python.org/downloads](https://www.python.org/downloads/)
2. Click the big yellow "Download Python" button
3. Run the installer
4. **IMPORTANT:** Check the box that says "Add Python to PATH" before clicking Install
5. Close and reopen your terminal

**Mac:**
1. Go to [python.org/downloads](https://www.python.org/downloads/)
2. Download and run the installer
3. Close and reopen your terminal

#### 3. Download this tool

Option A — If you know Git:
```
git clone https://github.com/YOUR_USERNAME/image-ranker.git
cd image-ranker
```

Option B — Download directly:
1. Click the green "Code" button on this page
2. Click "Download ZIP"
3. Unzip the folder somewhere you can find it (like your Desktop)
4. Open a terminal and navigate to that folder:
   ```
   cd Desktop/image-ranker
   ```

#### 4. Install Flask

In your terminal, type:
```
pip install flask
```

If that doesn't work, try:
```
pip3 install flask
```

You should see some text scroll by ending with "Successfully installed flask".

#### 5. Run the app

```
python compare.py
```

Or if that doesn't work:
```
python3 compare.py
```

You should see:
```
🖼️  Image Comparison Ranker
   Open http://localhost:5000 in your browser
```

#### 6. Open in your browser

Go to: **http://localhost:5000**

That's it! The app is running.

### Using the App

1. **Select your images folder:** Click the folder path at the top, then browse or paste the path to your images folder
2. **Compare images:** Click an image or press 1/2/3 to pick your favorite from each set of three
3. **Reject bad ones:** Press Q/W/E to instantly reject obvious losers (this speeds things up a lot!)
4. **Check progress:** The header shows how many images still need more votes
5. **View rankings:** Click "Rankings" to see your images sorted best to worst
6. **Organize:** Click "Organize into Folders" to sort your images into ranked subfolders

### Stopping the App

Press `Ctrl+C` in the terminal window, or just close the terminal.

### Starting Again Later

1. Open a terminal
2. Navigate to the image-ranker folder: `cd path/to/image-ranker`
3. Run: `python compare.py`
4. Open http://localhost:5000

Your previous rankings are saved in `scores.json` and will be remembered.
**Note** Running by launching the .bat file clears your scores and starts a new session!

### Troubleshooting

**"python is not recognized"**
- Python isn't installed, or isn't in your PATH. Reinstall Python and make sure to check "Add Python to PATH".

**"No module named flask"**
- Run `pip install flask` again. If you have multiple Python versions, try `pip3 install flask`.

**The browser shows "can't connect"**
- Make sure the terminal still shows the app running
- Make sure you're going to `http://localhost:5000` (not https)

**Images don't load**
- Check that your images folder actually contains images (.jpg, .png, .gif, .webp)
- Try a folder with fewer images first to test

### Tips for Faster Ranking

1. **Reject aggressively early on** — Use Q/W/E to cull obvious losers. Each rejection removes an image from all future comparisons.
2. **Trust your gut** — Quick decisions work fine. The math handles the rest.
3. **Keep going past "Ready"** — More comparisons = more accurate ranking. Stop when you're satisfied.
