#!/usr/bin/env python3
"""
Batch video processor with hierarchical HTML generation
Creates HTML viewers per directory and handles corrupted videos
"""

import os
import argparse
from pathlib import Path
from transformers import VideoLlavaForConditionalGeneration, VideoLlavaProcessor
from PIL import Image
import torch
import cv2
import numpy as np
from tqdm import tqdm
from html_viewer import generate_html_viewer, generate_camera_index, generate_root_index
from collections import defaultdict

class PersonDetector:
    def __init__(self):
        """Initialize OpenCV person detection"""
        try:
            self.net = cv2.dnn.readNet('yolov4.weights', 'yolov4.cfg')
            self.use_yolo = True
            print("Using YOLO for person detection")
        except:
            self.hog = cv2.HOGDescriptor()
            self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            self.use_yolo = False
            print("Using HOG for person detection")
    
    def detect_person_hog(self, frame):
        """Detect person using HOG + SVM"""
        height, width = frame.shape[:2]
        if width > 640:
            scale = 640 / width
            new_width = int(width * scale)
            new_height = int(height * scale)
            frame = cv2.resize(frame, (new_width, new_height))
        
        boxes, weights = self.hog.detectMultiScale(frame, winStride=(8,8), padding=(32,32), scale=1.05)
        return len(boxes) > 0
    
    def detect_person_yolo(self, frame):
        """Detect person using YOLO"""
        blob = cv2.dnn.blobFromImage(frame, 0.00392, (416, 416), (0, 0, 0), True, crop=False)
        self.net.setInput(blob)
        outputs = self.net.forward()
        
        for output in outputs:
            for detection in output:
                scores = detection[5:]
                class_id = np.argmax(scores)
                confidence = scores[class_id]
                
                if class_id == 0 and confidence > 0.5:
                    return True
        return False
    
    def has_person(self, frame):
        """Check if frame contains a person"""
        if self.use_yolo:
            return self.detect_person_yolo(frame)
        else:
            return self.detect_person_hog(frame)

class VideoProcessor:
    def __init__(self, model_name="LanguageBind/Video-LLaVA-7B-hf"):
        print(f"Loading LLM model: {model_name}")
        self.model = VideoLlavaForConditionalGeneration.from_pretrained(
            model_name, 
            torch_dtype=torch.float16,
            device_map="cuda"
        )
        self.processor = VideoLlavaProcessor.from_pretrained(model_name)
        self.person_detector = PersonDetector()
        print("Models loaded successfully")

    def sample_frames(self, video_file, num_frames=8):
        """Sample frames from video"""
        video = cv2.VideoCapture(str(video_file))
        total_frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        
        if total_frames == 0:
            video.release()
            return [], []
        
        interval = max(1, total_frames // num_frames)
        frames = []
        cv_frames = []
        
        for i in range(0, total_frames, interval):
            video.set(cv2.CAP_PROP_POS_FRAMES, i)
            ret, frame = video.read()
            if not ret:
                continue
            
            cv_frames.append(frame.copy())
            pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            frames.append(pil_img)
            
            if len(frames) == num_frames:
                break
        
        video.release()
        return frames, cv_frames

    def check_for_people(self, cv_frames):
        """Check if any frame contains people using OpenCV"""
        for frame in cv_frames:
            if self.person_detector.has_person(frame):
                return True
        return False

    def analyze_video_llm(self, video_path, prompt):
        """Analyze video with LLM (only called if people detected)"""
        try:
            frames, _ = self.sample_frames(video_path)
            if not frames:
                return "Error: Could not extract frames from video"
            
            full_prompt = f"USER: <video> {prompt} ASSISTANT:"
            inputs = self.processor(full_prompt, videos=frames, return_tensors="pt").to("cuda", torch.float16)
            
            with torch.no_grad():
                output = self.model.generate(
                    **inputs,
                    max_new_tokens=200,
                    temperature=0.01,
                    do_sample=True,
                    top_p=0.8
                )
            
            response = self.processor.decode(output[0], skip_special_tokens=True)
            if "ASSISTANT:" in response:
                response = response.split("ASSISTANT:")[-1].strip()
            
            return response
            
        except Exception as e:
            return f"Error processing video: {str(e)}"

    def process_video(self, video_path, description_prompt):
        """Two-stage processing: OpenCV detection first, then LLM if needed"""
        try:
            frames, cv_frames = self.sample_frames(video_path)
            if not frames:
                return "Error: Could not extract frames (corrupted video?)", False
            
            has_people = self.check_for_people(cv_frames)
            
            if has_people:
                description = self.analyze_video_llm(video_path, description_prompt)
                return description, True
            else:
                return "No people detected in video", False
                
        except Exception as e:
            return f"Error processing video: {str(e)}", False

def find_videos(directory, recursive=True):
    """Find all video files in directory"""
    video_extensions = {'.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv'}
    videos = []
    
    if recursive:
        for root, dirs, files in os.walk(directory):
            for file in files:
                if Path(file).suffix.lower() in video_extensions:
                    videos.append(Path(root) / file)
    else:
        for file in Path(directory).iterdir():
            if file.suffix.lower() in video_extensions:
                videos.append(file)
    
    return sorted(videos)

def main():
    parser = argparse.ArgumentParser(description='Batch process videos with hierarchical HTML generation')
    parser.add_argument('directory', help='Directory containing video files')
    parser.add_argument('--recursive', '-r', action='store_true', help='Process subdirectories recursively')
    parser.add_argument('--overwrite', '-o', action='store_true', help='Overwrite existing .txt files')
    parser.add_argument('--description-prompt', default='Describe what the person is doing in this video. Be specific and factual.',
                       help='Prompt for video description (only used when people detected)')
    
    args = parser.parse_args()
    
    # Initialize processor
    processor = VideoProcessor()
    
    # Find all videos
    videos = find_videos(args.directory, args.recursive)
    print(f"Found {len(videos)} videos")
    
    # Group videos by directory structure (camera/day)
    person_videos_by_dir = defaultdict(list)
    
    # Process videos
    for video_path in tqdm(videos, desc="Processing videos"):
        txt_path = video_path.with_suffix('.txt')
        
        # Skip if description exists and not overwriting
        if txt_path.exists() and not args.overwrite:
            with open(txt_path, 'r', encoding='utf-8') as f:
                description = f.read().strip()
            
            # Only include if it indicates people were found
            if "No people detected" not in description and "Error" not in description:
                person_videos_by_dir[video_path.parent].append((video_path, description))
            continue
        
        # Process video
        description, has_people = processor.process_video(video_path, args.description_prompt)
        
        # Save description
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(description)
        
        # Add to results if people found
        if has_people:
            person_videos_by_dir[video_path.parent].append((video_path, description))
        
        print(f"Processed: {video_path.name} - {'People found' if has_people else 'No people'}")
    
    # Generate HTML files hierarchically
    root_dir = Path(args.directory)
    cameras_data = []
    
    # Group by camera (assuming structure: camera/date/videos)
    cameras = defaultdict(dict)
    for day_dir, videos in person_videos_by_dir.items():
        if len(videos) == 0:
            continue
        
        # Generate day HTML (extract just the video paths from tuples)
        video_paths = [video_path for video_path, description in videos]
        html_path = generate_html_viewer(video_paths, day_dir)
        print(f"Generated day HTML: {html_path}")
        
        # Determine camera directory (parent of day)
        camera_dir = day_dir.parent if day_dir.parent != root_dir else day_dir
        cameras[camera_dir][day_dir] = len(videos)
    
    # Generate camera index files
    for camera_dir, day_data in cameras.items():
        camera_index = generate_camera_index(camera_dir, day_data)
        print(f"Generated camera index: {camera_index}")
        
        total_videos = sum(day_data.values())
        cameras_data.append((camera_dir, len(day_data), total_videos))
    
    # Generate root index
    if cameras_data:
        root_index = generate_root_index(root_dir, cameras_data)
        print(f"Generated root index: {root_index}")
    
    print(f"\nProcessing complete!")
    print(f"Total directories with people: {len(person_videos_by_dir)}")
    print(f"Total videos with people: {sum(len(videos) for videos in person_videos_by_dir.values())}")

if __name__ == "__main__":
    main()