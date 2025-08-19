import os
import requests
import zipfile
import xml.etree.ElementTree as ET
import pandas as pd
from pathlib import Path
import json

class MedQuADDownloader:
    def __init__(self, data_dir="data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.github_url = "https://github.com/abachaa/MedQuAD/archive/refs/heads/master.zip"
        self.processed_data_file = self.data_dir / "medquad_processed.json"
        
    def download_dataset(self):
        """Download the MedQuAD dataset from GitHub"""
        print("Downloading MedQuAD dataset...")
        
        zip_path = self.data_dir / "medquad.zip"
        
        try:
            response = requests.get(self.github_url, stream=True)
            response.raise_for_status()
            
            with open(zip_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print("Download completed. Extracting files...")
            
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(self.data_dir)
            
            # Remove the zip file
            zip_path.unlink()
            print("Dataset extracted successfully!")
            
            return True
            
        except Exception as e:
            print(f"Error downloading dataset: {e}")
            return False
    
    def parse_xml_files(self):
        """Parse XML files and extract Q&A pairs"""
        print("Parsing XML files...")
        
        qa_pairs = []
        medquad_dir = self.data_dir / "MedQuAD-master"
        
        if not medquad_dir.exists():
            print("MedQuAD directory not found. Please download the dataset first.")
            return []
        
        # Find all XML files in subdirectories
        xml_files = list(medquad_dir.rglob("*.xml"))
        
        for xml_file in xml_files:
            try:
                tree = ET.parse(xml_file)
                root = tree.getroot()
                
                # Extract source information
                source = xml_file.parent.name
                
                # Parse QAPairs
                for qa_pair in root.findall('.//QAPair'):
                    question_elem = qa_pair.find('Question')
                    answer_elem = qa_pair.find('Answer')
                    
                    if question_elem is not None and answer_elem is not None:
                        question = question_elem.text.strip() if question_elem.text else ""
                        answer = answer_elem.text.strip() if answer_elem.text else ""
                        
                        if question and answer:
                            qa_pairs.append({
                                'question': question,
                                'answer': answer,
                                'source': source,
                                'file': xml_file.name
                            })
                            
            except Exception as e:
                print(f"Error parsing {xml_file}: {e}")
                continue
        
        print(f"Extracted {len(qa_pairs)} Q&A pairs")
        return qa_pairs
    
    def process_and_save(self):
        """Download, process, and save the dataset"""
        if not self.processed_data_file.exists():
            # Download if not already done
            if not (self.data_dir / "MedQuAD-master").exists():
                if not self.download_dataset():
                    return False
            
            # Parse XML files
            qa_pairs = self.parse_xml_files()
            
            if qa_pairs:
                # Save processed data
                with open(self.processed_data_file, 'w', encoding='utf-8') as f:
                    json.dump(qa_pairs, f, indent=2, ensure_ascii=False)
                
                print(f"Processed data saved to {self.processed_data_file}")
                return True
            else:
                print("No Q&A pairs found!")
                return False
        else:
            print("Processed data already exists!")
            return True
    
    def load_processed_data(self):
        """Load the processed Q&A data"""
        if self.processed_data_file.exists():
            with open(self.processed_data_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            print("Processed data not found. Please run process_and_save() first.")
            return []

if __name__ == "__main__":
    downloader = MedQuADDownloader()
    downloader.process_and_save()
