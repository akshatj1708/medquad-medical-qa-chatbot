#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script to set up required dependencies for the Medical Q&A System.
This includes downloading NLTK data and spaCy models.
"""
import os
import sys
import subprocess
import platform
import os
import shutil
import importlib
import warnings
from pathlib import Path

def print_header():
    """Print a formatted header."""
    print("\n" + "=" * 60)
    print("Medical Q&A System - Dependency Setup")
    print("=" * 60)
    print(f"Platform: {platform.system()} {platform.release()}")
    print(f"Python: {platform.python_version()}")
    print("=" * 60 + "\n")

def check_python_version():
    """Check if Python version is compatible."""
    required = (3, 8)
    current = sys.version_info[:2]
    if current < required:
        print(f"[!] Error: Python {required[0]}.{required[1]}+ is required. You have {current[0]}.{current[1]}.")
        return False
    print(f"[OK] Python version: {current[0]}.{current[1]}")
    return True

def run_command(command, cwd=None, check=True):
    """Run a shell command and return its output."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            check=check,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.CalledProcessError as e:
        return False, e.stdout, e.stderr

def install_packages():
    """Install required Python packages."""
    print("\nInstalling required packages...")
    
    # First upgrade pip
    print("Upgrading pip...")
    success, _, _ = run_command(f"{sys.executable} -m pip install --upgrade pip")
    if not success:
        print("[!] Warning: Failed to upgrade pip. Continuing anyway...")
    
    # Install packages from requirements.txt with retries
    max_retries = 3
    for attempt in range(max_retries):
        print(f"\nAttempt {attempt + 1}/{max_retries} to install packages...")
        cmd = [
            sys.executable, "-m", "pip", "install", 
            "--prefer-binary",  # Prefer pre-built wheels
            "--no-cache-dir",   # Avoid using cached packages
            "-r", "requirements.txt"
        ]
        success, out, err = run_command(" ".join(cmd), check=False)
        
        if success:
            print("[OK] Successfully installed packages")
            return True
        
        print(f"[!] Attempt {attempt + 1} failed with error:")
        print(err)
        
        if attempt < max_retries - 1:
            print("Retrying...")
    
    print("\n[!] Failed to install all packages after multiple attempts.")
    print("You may need to install some packages manually or use a different Python version.")
    return False

def download_nltk_data():
    """Download required NLTK data."""
    print("\nDownloading NLTK data...")
    try:
        import nltk
        nltk.download('punkt', quiet=True)
        nltk.download('stopwords', quiet=True)
        nltk.download('wordnet', quiet=True)
        print("[OK] NLTK data downloaded")
        return True
    except Exception as e:
        print(f"[!] Error downloading NLTK data: {e}")
        print("You can download it manually with:")
        print("python -c \"import nltk; nltk.download('punkt'); nltk.download('stopwords'); nltk.download('wordnet')\"")
        return False

def download_spacy_model():
    """Download the spaCy English model."""
    print("\nSetting up spaCy English model...")
    
    # First try to import the model directly
    try:
        import en_core_web_sm
        print("[OK] spaCy English model is already installed")
        return True
    except ImportError:
        pass  # Continue to download
    
    # If not found, try to download it
    try:
        import spacy.cli
        print("Downloading spaCy English model (this may take a while)...")
        spacy.cli.download("en_core_web_sm")
        print("[OK] spaCy English model downloaded")
        return True
    except Exception as e:
        print(f"[!] Error downloading spaCy model: {e}")
        print("\nYou can try installing it manually with one of these commands:")
        print("1. Using pip (recommended):")
        print("   pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.7.1/en_core_web_sm-3.7.1-py3-none-any.whl")
        print("2. Using spacy:")
        print("   python -m spacy download en_core_web_sm")
        return False

def check_dependencies():
    """Check if all required dependencies are installed."""
    print("\nChecking installed dependencies...")
    required = {
        'flask': 'Flask',
        'flask_cors': 'flask-cors',
        'numpy': 'numpy',
        'pandas': 'pandas',
        'sklearn': 'scikit-learn',
        'nltk': 'nltk',
        'bs4': 'beautifulsoup4',
        'sentence_transformers': 'sentence-transformers',
        'faiss': 'faiss-cpu-noavx2',
        'annoy': 'annoy',
        'spacy': 'spacy',
        'en_core_web_sm': 'spacy model (en_core_web_sm)'
    }
    
    all_ok = True
    for module, name in required.items():
        try:
            importlib.import_module(module)
            print(f"[OK] {name}")
        except ImportError:
            print(f"[!] Missing: {name}")
            all_ok = False
    
    return all_ok

def main():
    print_header()
    
    if not check_python_version():
        print("\n[!] Python version check failed. Please use Python 3.8-3.12 for best compatibility.")
        print("   Python 3.13+ is not fully supported on Windows due to dependency issues.")
        print("   Consider using Python 3.10 or 3.11 for better compatibility.")
        sys.exit(1)
    
    print("\nInstalling packages (this may take several minutes)...")
    if not install_packages():
        print("\n[!] Some packages failed to install automatically.")
        print("   This is common on Windows with Python 3.13+.")
        print("   Please try the following steps:")
        print("   1. Install Microsoft Visual C++ Build Tools")
        print("   2. Or use Python 3.10 or 3.11 instead")
        print("   3. Or install packages manually from .whl files")
    
    print("\nSetting up NLTK data...")
    download_nltk_data()
    
    print("\nSetting up spaCy model...")
    download_spacy_model()
    
    print("\nVerifying installation...")
    if not check_dependencies():
        print("\n[!] Some dependencies are missing or not properly installed.")
        print("The application may not work as expected.")
        print("Please check the error messages above and install missing packages manually.")
        print("\nTroubleshooting tips:")
        print("1. Try running: pip install --upgrade pip setuptools wheel")
        print("2. Install Microsoft Visual C++ Build Tools")
        print("3. Use Python 3.10 or 3.11 instead of 3.13")
        print("4. Install packages one by one from the requirements.txt file")
    else:
        print("\n[OK] All dependencies are installed!")
    
    print("\n=== Setup Completed ===")
    print("You can now try running the application with: python app.py")
    print("\nNote: If you encounter any issues, please check the README.md file")
    print("for detailed installation instructions and troubleshooting tips.")

if __name__ == "__main__":
    main()
